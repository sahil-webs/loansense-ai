from datetime import timedelta

import pytest
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.autogenerate import compare_metadata
from sqlalchemy import select

from api import db
from tests.conftest import PASSWORD


def login(client, username="officer1", password=PASSWORD):
    return client.post("/auth/login", json={"username": username, "password": password})


@pytest.mark.parametrize(
    "method, url",
    [("GET", "/applications"), ("GET", "/applications/1"), ("POST", "/applications"), ("POST", "/applications/1/documents"),
     ("POST", "/applications/1/credit-report"), ("PATCH", "/fields/1"), ("POST", "/applications/1/review"),
     ("POST", "/applications/1/decision"), ("GET", "/users"), ("POST", "/users"),
     ("PATCH", "/users/1"), ("POST", "/auth/logout")],
)
def test_everything_needs_sign_in(app_client, method, url):
    assert app_client.request(method, url).status_code == 401
    wrong = {"Authorization": "Bearer made-up"}
    assert app_client.request(method, url, headers=wrong).status_code == 401


def test_admin_cannot_handle_loans_and_officer_cannot_manage_users(sign_in):
    admin, officer = sign_in("boss", "admin"), sign_in("officer1", "officer")
    assert admin.post("/applications/1/decision").status_code == 403
    assert admin.get("/applications/1").status_code == 403
    assert officer.get("/users").status_code == 403
    assert officer.post("/users").status_code == 403


def test_wrong_password_and_unknown_user_look_the_same(app_client, sign_in):
    sign_in("officer1", "officer")
    wrong = login(app_client, password="not the password")
    unknown = login(app_client, username="nobody")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_five_wrong_passwords_lock_the_account(app_client, sign_in):
    sign_in("officer1", "officer")
    for _ in range(5):
        login(app_client, password="not the password")
    assert login(app_client).status_code == 401  # even the right password
    with db.transaction() as conn:  # 15 minutes later
        conn.execute(db.users.update().values(locked_until=db.now() - timedelta(seconds=1)))
    assert login(app_client).status_code == 200


def test_sign_out_and_expiry_end_the_session(sign_in):
    client = sign_in("officer1", "officer")
    assert client.get("/applications/1").status_code == 404  # signed in, nothing there yet
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/applications/1").status_code == 401

    other = sign_in("officer2", "officer")
    with db.transaction() as conn:
        conn.execute(db.sessions.update().values(expires_at=db.now() - timedelta(seconds=1)))
    assert other.get("/applications/1").status_code == 401


def test_disabled_user_is_out_at_once(app_client, sign_in):
    admin, officer = sign_in("boss", "admin"), sign_in("officer1", "officer")
    ids = {user["username"]: user["id"] for user in admin.get("/users").json()}
    assert admin.patch(f"/users/{ids['officer1']}", json={"active": False}).status_code == 200
    assert officer.get("/applications/1").status_code == 401
    assert login(app_client).status_code == 401
    assert admin.patch(f"/users/{ids['boss']}", json={"active": False}).status_code == 409

    admin.patch(f"/users/{ids['officer1']}", json={"active": True})
    assert login(app_client).status_code == 200


def test_admin_adds_a_user(app_client, sign_in):
    admin = sign_in("boss", "admin")
    new = {"username": "New.Officer", "password": PASSWORD, "role": "officer"}
    added = admin.post("/users", json=new)
    assert added.status_code == 201
    assert "password" not in added.text
    assert login(app_client, username="new.officer").status_code == 200
    assert admin.post("/users", json=new).status_code == 409
    assert admin.post("/users", json=new | {"username": "x2x", "password": "short"}).status_code == 422
    assert admin.post("/users", json=new | {"username": "x2x", "role": "owner"}).status_code == 422


def test_passwords_and_tokens_are_not_stored(sign_in):
    client = sign_in("officer1", "officer")
    token = client.headers["Authorization"].removeprefix("Bearer ")
    with db.transaction() as conn:
        assert conn.scalar(select(db.users.c.password_hash)).startswith("$argon2id$")
        assert conn.scalar(select(db.sessions.c.token_hash)) != token


def test_upgrade_keeps_old_applications_and_asks_for_a_report(app_client, sign_in):
    config = Config()
    config.set_main_option("script_location", "migrations")
    sign_in("officer1", "officer")
    command.downgrade(config, "0001")
    with db.transaction() as conn:
        for status in ("reviewed", "approved"):
            conn.execute(db.applications.insert().values(
                applicant_name="Old", amount_paise=100, rate_points=0, months=1, status=status,
                created_by=1))
    db.upgrade()
    with db.transaction() as conn:
        statuses = conn.scalars(select(db.applications.c.status).order_by(db.applications.c.id))
        assert list(statuses) == ["new", "approved"]


def test_migrations_match_the_tables(app_client):
    with db.transaction() as conn:
        assert compare_metadata(MigrationContext.configure(conn), db.metadata) == []
