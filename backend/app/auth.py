"""Password hashing, JWT authentication, and token revocation helpers."""

from datetime import datetime, timedelta, timezone
import threading
import time
import uuid

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import delete, exists, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import RevokedToken, User
from app.schemas import MAX_INT32_ID

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    bearerFormat="JWT",
    description="Вставьте access_token, полученный из POST /api/auth/login или POST /api/auth/register",
)

_cleanup_lock = threading.Lock()
_last_cleanup_monotonic = 0.0
_CLEANUP_INTERVAL_SECONDS = 300.0


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


# Precomputed hash with identical bcrypt cost factor to equalize login timing on unknown accounts
DUMMY_PASSWORD_HASH = hash_password("timing-equalizer-placeholder-2026")


def verify_password(plain_password: str, password_hash: str) -> bool:
    password_bytes = plain_password.encode("utf-8")
    if len(password_bytes) > 72:
        return False
    try:
        return bcrypt.checkpw(password_bytes, password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_bearer_payload(
    credentials: HTTPAuthorizationCredentials | None,
    db: Session,
) -> tuple[User, dict]:
    auth_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Требуется авторизация",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise auth_error

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "jti"]},
        )
        raw_sub = payload.get("sub")
        if not isinstance(raw_sub, str) or not raw_sub.isascii() or not raw_sub.isdigit():
            raise auth_error
        user_id = int(raw_sub)
        if user_id < 1 or user_id > MAX_INT32_ID:
            raise auth_error
        jti = payload.get("jti")
        if not isinstance(jti, str) or not (1 <= len(jti) <= 64) or "\x00" in jti:
            raise auth_error
    except (jwt.PyJWTError, TypeError, ValueError):
        raise auth_error

    row = db.execute(
        select(User, exists().where(RevokedToken.jti == jti).label("is_revoked")).where(
            User.id == user_id
        )
    ).one_or_none()
    if row is None or row.is_revoked:
        raise auth_error
    return row[0], payload


def _maybe_prune_expired_tokens(db: Session, now: datetime) -> None:
    global _last_cleanup_monotonic
    now_mono = time.monotonic()
    with _cleanup_lock:
        if now_mono - _last_cleanup_monotonic < _CLEANUP_INTERVAL_SECONDS:
            return
        _last_cleanup_monotonic = now_mono

    if db.bind is not None and db.bind.dialect.name == "postgresql":
        db.execute(
            text(
                "DELETE FROM revoked_tokens "
                "WHERE ctid IN (SELECT ctid FROM revoked_tokens WHERE expires_at < :now LIMIT 500)"
            ),
            {"now": now},
        )
    else:
        db.execute(delete(RevokedToken).where(RevokedToken.expires_at < now))


def revoke_token_payload(db: Session, payload: dict) -> None:
    jti = payload.get("jti")
    exp = payload.get("exp")
    if (
        not isinstance(jti, str)
        or not (1 <= len(jti) <= 64)
        or "\x00" in jti
        or not isinstance(exp, (int, float))
    ):
        return
    now = datetime.now(timezone.utc)
    expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)

    _maybe_prune_expired_tokens(db, now)

    dialect_name = db.bind.dialect.name if db.bind is not None else ""
    if dialect_name == "postgresql":
        db.execute(
            pg_insert(RevokedToken)
            .values(jti=jti, expires_at=expires_at)
            .on_conflict_do_nothing(index_elements=["jti"])
        )
        db.commit()
        return
    if dialect_name == "sqlite":
        db.execute(
            sqlite_insert(RevokedToken)
            .values(jti=jti, expires_at=expires_at)
            .on_conflict_do_nothing(index_elements=["jti"])
        )
        db.commit()
        return

    db.add(RevokedToken(jti=jti, expires_at=expires_at))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    user, _payload = decode_bearer_payload(credentials, db)
    return user


def get_current_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> tuple[User, dict]:
    return decode_bearer_payload(credentials, db)
