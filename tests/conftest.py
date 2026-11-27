"""Fixtures compartidas de pytest para aislamiento de base SQLite."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend.app import create_app
from backend.shared.database import init_database


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Inicializa una base SQLite temporal con semillas por cada test."""
    test_db = tmp_path / "test_sica.db"
    monkeypatch.setenv("ASISTENCIA_DB_PATH", str(test_db))
    init_database(seed=True)
    return test_db


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Instancia un TestClient FastAPI sobre una BD temporal aislada."""
    test_db = tmp_path / "test_api_sica.db"
    monkeypatch.setenv("ASISTENCIA_DB_PATH", str(test_db))
    application = create_app()
    with TestClient(application) as test_client:
        yield test_client


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    """Inicia sesión como Administrador y devuelve headers Bearer."""
    res = client.post(
        "/api/auth/login",
        json={"username": "admin.scm", "password": "admin123"},
    )
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def preceptor_headers(client: TestClient) -> dict[str, str]:
    """Inicia sesión como Preceptor/a y devuelve headers Bearer."""
    res = client.post(
        "/api/auth/login",
        json={"username": "preceptor.scm", "password": "preceptor123"},
    )
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
