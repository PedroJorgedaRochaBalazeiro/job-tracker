from fastapi.testclient import TestClient

from job_tracker.db import build_engine, get_engine
from job_tracker.main import app


def test_health_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_reports_database_failure_without_details(client: TestClient) -> None:
    broken = build_engine("postgresql+psycopg://user:segredo@127.0.0.1:1/nada")
    app.dependency_overrides[get_engine] = lambda: broken

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}
