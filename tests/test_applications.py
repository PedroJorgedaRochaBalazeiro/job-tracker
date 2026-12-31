from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from job_tracker.models import TRANSITIONS, ApplicationStatus
from tests.conftest import ROOT

FLOW = ["applied", "interview", "offer", "accepted"]


def create(client: TestClient, **fields: Any) -> dict[str, Any]:
    response = client.post("/applications", json={"company": "Acme", "position": "Dev"} | fields)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def move(client: TestClient, application_id: int, status: str) -> int:
    url = f"/applications/{application_id}/status"
    return client.post(url, json={"status": status}).status_code


def test_create_and_get(client: TestClient) -> None:
    created = create(client, company="  Açores Tech ", url="https://example.com/1", notes="Olá")

    assert created["company"] == "Açores Tech"
    assert created["status"] == "saved"
    assert client.get(f"/applications/{created['id']}").json() == created


@pytest.mark.parametrize(
    "fields",
    [
        {"company": "   "},
        {"position": "x" * 201},
        {"notes": "a\x00b"},
        {"url": "javascript:alert(1)"},
        {"url": "https://example.com/" + "a" * 2000},
        {"status": "accepted"},
    ],
)
def test_create_rejects_invalid_data(client: TestClient, fields: dict[str, str]) -> None:
    response = client.post("/applications", json={"company": "Acme", "position": "Dev"} | fields)

    assert response.status_code == 422


def test_update_changes_only_sent_fields(client: TestClient) -> None:
    created = create(client, notes="antes", url="https://example.com/")
    url = f"/applications/{created['id']}"

    updated = client.patch(url, json={"position": "Backend", "notes": None}).json()

    assert (updated["company"], updated["position"]) == ("Acme", "Backend")
    assert (updated["notes"], updated["url"]) == (None, "https://example.com/")
    assert updated["updated_at"] > created["updated_at"]


@pytest.mark.parametrize("body", [{"company": None}, {"status": "applied"}])
def test_update_rejects_invalid_data(client: TestClient, body: dict[str, Any]) -> None:
    created = create(client)

    assert client.patch(f"/applications/{created['id']}", json=body).status_code == 422


def test_full_flow_is_recorded(client: TestClient) -> None:
    application_id = create(client)["id"]

    assert [move(client, application_id, status) for status in FLOW] == [200] * 4

    history = client.get(f"/applications/{application_id}/history").json()
    assert [change["to_status"] for change in history] == ["saved", *FLOW]
    assert [change["from_status"] for change in history] == [None, "saved", *FLOW[:-1]]
    assert all(change["changed_at"] for change in history)


def test_every_transition_follows_the_rules(client: TestClient) -> None:
    path = [ApplicationStatus.SAVED, *map(ApplicationStatus, FLOW)]
    routes = {status: FLOW[:index] for index, status in enumerate(path)}
    routes |= {ApplicationStatus.REJECTED: ["rejected"], ApplicationStatus.WITHDRAWN: ["withdrawn"]}
    for current, route in routes.items():
        for target in ApplicationStatus:
            application_id = create(client)["id"]
            for step in route:
                assert move(client, application_id, step) == 200
            expected = 200 if target in TRANSITIONS[current] else 409
            assert move(client, application_id, target) == expected, (current, target)


def test_invalid_transition_changes_nothing(client: TestClient) -> None:
    application_id = create(client)["id"]

    response = client.post(f"/applications/{application_id}/status", json={"status": "offer"})

    assert response.status_code == 409
    assert response.json()["detail"] == "Não é possível passar de 'saved' para 'offer'."
    assert client.get(f"/applications/{application_id}").json()["status"] == "saved"
    assert len(client.get(f"/applications/{application_id}/history").json()) == 1


def test_simultaneous_changes_are_applied_once(client: TestClient) -> None:
    application_id = create(client)["id"]

    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda _: move(client, application_id, "applied"), range(4)))

    assert sorted(codes) == [200, 409, 409, 409]
    assert len(client.get(f"/applications/{application_id}/history").json()) == 2


def test_list_filters_and_paginates(client: TestClient) -> None:
    ids = [create(client, company=f"Empresa {n}")["id"] for n in range(5)]
    for application_id in ids[:3]:
        move(client, application_id, "applied")

    page = client.get("/applications", params={"status": "applied", "limit": 2}).json()
    rest = client.get("/applications", params={"status": "applied", "limit": 2, "offset": 2}).json()

    assert (page["total"], page["limit"], page["offset"]) == (3, 2, 0)
    assert [item["id"] for item in page["items"] + rest["items"]] == ids[2::-1]
    assert client.get("/applications").json()["total"] == 5


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"status": "x"}])
def test_list_rejects_invalid_params(client: TestClient, params: dict[str, Any]) -> None:
    assert client.get("/applications", params=params).status_code == 422


def test_delete_removes_history(client: TestClient, engine: Engine) -> None:
    application_id = create(client)["id"]

    assert client.delete(f"/applications/{application_id}").status_code == 204
    assert client.get(f"/applications/{application_id}").status_code == 404
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM status_changes")) == 0


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", ""), ("PATCH", ""), ("DELETE", ""), ("GET", "/history"), ("POST", "/status")],
)
def test_unknown_application(client: TestClient, method: str, path: str) -> None:
    body = {"PATCH": {}, "POST": {"status": "applied"}}.get(method)

    response = client.request(method, f"/applications/999{path}", json=body)

    assert response.status_code == 404
    assert client.request(method, f"/applications/{2**40}{path}", json=body).status_code == 422


def test_migrations_match_models_and_can_be_reverted(engine: Engine) -> None:
    config = Config(ROOT / "alembic.ini")
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.check(config)
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        connection.commit()
