"""Tests use a temporary SQLite file, or PostgreSQL when TEST_DATABASE_URL is set.

Everything in the TEST_DATABASE_URL database is deleted, so its name must end in "_test".
"""
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import make_url, text

from api import auth, db
from api.main import app

PASSWORD = "correct horse 1"


@pytest.fixture(autouse=True)
def no_real_claude_calls(monkeypatch):
    """A developer may have a key on their computer. Tests must never spend their money."""
    monkeypatch.setattr("rag.answer.get_client", lambda: None)


@pytest.fixture
def app_client(tmp_path, monkeypatch):
    monkeypatch.setenv("LOANSENSE_STORAGE", str(tmp_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    if url := os.environ.get("TEST_DATABASE_URL"):
        assert make_url(url).database.endswith("_test"), "Refusing to empty this database."
        monkeypatch.setenv("DATABASE_URL", url)
        with db.transaction() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    with TestClient(app) as client:
        yield client


@pytest.fixture
def sign_in(app_client):
    """Create a user and return a client that is signed in as them."""
    def make(username, role):
        with db.transaction() as conn:
            auth.create_user(conn, username, PASSWORD, role)
        client = TestClient(app)
        login = {"username": username, "password": PASSWORD}
        client.headers["Authorization"] = (
            "Bearer " + client.post("/auth/login", json=login).json()["token"])
        return client
    return make
