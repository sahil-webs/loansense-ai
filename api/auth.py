"""Sign in, sessions and roles."""
import hashlib
import secrets
from datetime import timedelta
from typing import Annotated, Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, StringConstraints
from sqlalchemy import case, select
from sqlalchemy.exc import IntegrityError

from api import db
from api.db import sessions, users

SESSION_LENGTH = timedelta(hours=8)  # one working day
MAX_FAILED_LOGINS = 5
LOCK_LENGTH = timedelta(minutes=15)
LOGIN_FAILED = "Wrong username or password. After 5 wrong tries, wait 15 minutes."

Username = Annotated[str, StringConstraints(
    strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9_.-]{3,50}$")]
NewPassword = Annotated[str, StringConstraints(min_length=10, max_length=200)]
Role = Literal["officer", "admin"]

hasher = PasswordHasher()
# Checked when the username does not exist, so both cases take equally long to answer.
UNKNOWN_USER_HASH = hasher.hash(secrets.token_hex())

router = APIRouter()
bearer = HTTPBearer(auto_error=False)


class Login(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=50)]
    password: Annotated[str, StringConstraints(max_length=200)]


class NewUser(BaseModel):
    username: Username
    password: NewPassword
    role: Role


class UserChange(BaseModel):
    active: bool


def hash_token(token: str) -> str:
    """A plain fast hash is enough here: a 256-bit random token cannot be guessed."""
    return hashlib.sha256(token.encode()).hexdigest()


def signed_in(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    """Find the user behind the token. Checked on every request, so disabling works at once."""
    if credentials:
        with db.transaction() as conn:
            user = conn.execute(
                select(users.c.id, users.c.username, users.c.role, sessions.c.token_hash)
                .join(sessions, sessions.c.user_id == users.c.id)
                .where(sessions.c.token_hash == hash_token(credentials.credentials),
                       sessions.c.expires_at > db.now(), users.c.active)
            ).one_or_none()
        if user:
            return user
    raise HTTPException(401, "Please sign in.", headers={"WWW-Authenticate": "Bearer"})


def require(role: Role):
    def check(user: Annotated[object, Depends(signed_in)]):
        if user.role != role:
            raise HTTPException(403, f"Only an {role} can do this.")
        return user
    return check


Officer = Annotated[object, Depends(require("officer"))]
Admin = Annotated[object, Depends(require("admin"))]


def create_user(conn, username: str, password: str, role: Role) -> int:
    return conn.execute(users.insert().values(
        username=username, password_hash=hasher.hash(password), role=role
    )).inserted_primary_key[0]


def password_matches(password_hash: str, password: str) -> bool:
    try:
        return hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


@router.post("/auth/login")
def login(body: Login):
    now = db.now()
    with db.transaction() as conn:
        user = conn.execute(
            select(users, (users.c.locked_until > now).label("locked"))
            .where(users.c.username == body.username)
        ).one_or_none()
    # The slow password check happens outside a transaction, so nobody else has to wait.
    matches = password_matches(user.password_hash if user else UNKNOWN_USER_HASH, body.password)

    if user is None or user.locked or not user.active or not matches:
        if user and not user.locked and not matches:
            count = users.c.failed_logins + 1
            with db.transaction() as conn:
                conn.execute(users.update().where(users.c.id == user.id).values(
                    failed_logins=case((count >= MAX_FAILED_LOGINS, 0), else_=count),
                    locked_until=case((count >= MAX_FAILED_LOGINS, now + LOCK_LENGTH),
                                      else_=users.c.locked_until)))
        # The same message every time, so nobody can find out which usernames exist.
        raise HTTPException(401, LOGIN_FAILED)

    token = secrets.token_urlsafe(32)
    with db.transaction() as conn:
        conn.execute(users.update().where(users.c.id == user.id)
                     .values(failed_logins=0, locked_until=None))
        conn.execute(sessions.delete().where(sessions.c.expires_at <= now))
        conn.execute(sessions.insert().values(
            token_hash=hash_token(token), user_id=user.id, expires_at=now + SESSION_LENGTH))
        db.log(conn, user.id, "signed in")
    return {"token": token, "username": user.username, "role": user.role}


@router.post("/auth/logout", status_code=204)
def logout(user: Annotated[object, Depends(signed_in)]):
    with db.transaction() as conn:
        conn.execute(sessions.delete().where(sessions.c.token_hash == user.token_hash))


@router.get("/users")
def list_users(_: Admin):
    with db.transaction() as conn:
        rows = conn.execute(select(users.c.id, users.c.username, users.c.role, users.c.active)
                            .order_by(users.c.username))
        return [dict(row._mapping) for row in rows]


@router.post("/users", status_code=201)
def add_user(body: NewUser, admin: Admin):
    try:
        with db.transaction() as conn:
            user_id = create_user(conn, body.username, body.password, body.role)
            db.log(conn, admin.id, f"created {body.role} {body.username}")
    except IntegrityError:
        raise HTTPException(409, "This username is already taken.")
    return {"id": user_id, "username": body.username, "role": body.role, "active": True}


@router.patch("/users/{user_id}")
def change_user(user_id: int, body: UserChange, admin: Admin):
    if user_id == admin.id:
        raise HTTPException(409, "You cannot change your own account.")
    with db.transaction() as conn:
        user = conn.execute(
            users.update().where(users.c.id == user_id).values(active=body.active)
            .returning(users.c.id, users.c.username, users.c.role, users.c.active)
        ).one_or_none()
        if user is None:
            raise HTTPException(404, "User not found.")
        if not body.active:
            conn.execute(sessions.delete().where(sessions.c.user_id == user_id))
        db.log(conn, admin.id, f"{'enabled' if body.active else 'disabled'} {user.username}")
    return dict(user._mapping)
