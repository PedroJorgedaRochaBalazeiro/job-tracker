from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import Engine, make_url, text

from job_tracker.db import build_engine, get_engine
from job_tracker.main import app

ROOT = Path(__file__).parent.parent


class TestSettings(BaseSettings):
    __test__ = False
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    test_database_url: SecretStr


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    url = TestSettings().test_database_url.get_secret_value()  # type: ignore[call-arg]
    # Os testes apagam tudo: recusar qualquer base de dados que não seja de testes.
    if not (make_url(url).database or "").endswith("_test"):
        pytest.exit("TEST_DATABASE_URL tem de apontar para uma base de dados terminada em _test.")
    engine = build_engine(url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
        config = Config(ROOT / "alembic.ini")
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def client(engine: Engine) -> Iterator[TestClient]:
    app.dependency_overrides[get_engine] = lambda: engine
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE applications RESTART IDENTITY CASCADE"))
