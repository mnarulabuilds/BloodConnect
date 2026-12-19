import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from bson import ObjectId

from app.config import get_settings

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 72
_PASSWORD_UPPER = re.compile(r"[A-Z]")
_PASSWORD_DIGIT = re.compile(r"[0-9]")


def validate_password_strength(password: str) -> str:
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError("Password must be at least 8 characters")
    if len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError("Password must be at most 72 characters")
    if not _PASSWORD_UPPER.search(password):
        raise ValueError("Password must contain at least one uppercase letter")
    if not _PASSWORD_DIGIT.search(password):
        raise ValueError("Password must contain at least one number")
    return password


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def _jwt_expires(delta_str: str) -> datetime:
    now = datetime.now(timezone.utc)
    if delta_str.endswith("m"):
        return now + timedelta(minutes=int(delta_str[:-1]))
    if delta_str.endswith("d"):
        return now + timedelta(days=int(delta_str[:-1]))
    return now + timedelta(minutes=15)


def create_access_token(user_id: ObjectId | str) -> str:
    settings = get_settings()
    exp = _jwt_expires(settings["JWT_ACCESS_EXPIRE"])
    return jwt.encode(
        {"id": str(user_id), "type": "access", "exp": exp},
        settings["JWT_SECRET"],
        algorithm="HS256",
    )


def create_refresh_token(user_id: ObjectId | str) -> str:
    settings = get_settings()
    exp = _jwt_expires(settings["JWT_REFRESH_EXPIRE"])
    return jwt.encode(
        {"id": str(user_id), "type": "refresh", "exp": exp},
        settings["JWT_SECRET"],
        algorithm="HS256",
    )


def decode_token(token: str) -> dict:
    settings = get_settings()
    return jwt.decode(token, settings["JWT_SECRET"], algorithms=["HS256"])


def decode_access_token(token: str) -> dict:
    payload = decode_token(token)
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Access token required")
    return payload


def decode_refresh_token(token: str) -> dict:
    payload = decode_token(token)
    if payload.get("type") != "refresh":
        raise jwt.InvalidTokenError("Refresh token required")
    return payload


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_reset_token() -> tuple[str, str, datetime]:
    raw = secrets.token_hex(20)
    hashed = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    expire = datetime.now(timezone.utc) + timedelta(minutes=10)
    return raw, hashed, expire


def generate_verification_token() -> tuple[str, str, datetime]:
    raw = secrets.token_hex(20)
    hashed = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    expire = datetime.now(timezone.utc) + timedelta(hours=24)
    return raw, hashed, expire
