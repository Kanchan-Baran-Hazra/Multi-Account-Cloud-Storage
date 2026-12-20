"""Password hashing and signed tokens."""
import hashlib
import hmac
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

import jwt

from backend import config
from backend.database import metadata_manager as meta


class AuthError(Exception):
    pass


def hash_password(password: str, salt: str = None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
    return digest, salt


def verify_password(password: str, digest: str, salt: str) -> bool:
    return hmac.compare_digest(hash_password(password, salt)[0], digest)


def create_token(user_id: int, purpose: str = "access", minutes: int = None) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes or config.TOKEN_EXPIRE_HOURS * 60)
    return jwt.encode({"sub": str(user_id), "purpose": purpose, "exp": exp}, config.SECRET_KEY, algorithm="HS256")


def decode_token(token: str, purpose: str = "access") -> int:
    try:
        data = jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise AuthError("invalid or expired token") from exc
    if data.get("purpose") != purpose:
        raise AuthError("wrong token type")
    return int(data["sub"])


def register(email: str, password: str) -> dict:
    email = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise AuthError("enter a valid email address")
    if len(password) < 8:
        raise AuthError("password must be at least 8 characters")
    digest, salt = hash_password(password)
    try:
        user_id = meta.create_user(email, digest, salt)
    except sqlite3.IntegrityError:
        raise AuthError("an account with this email already exists")
    return meta.get_user(user_id)


def login(email: str, password: str) -> dict:
    user = meta.get_user_by_email(email.strip().lower())
    if not user or not verify_password(password, user["password_hash"], user["salt"]):
        raise AuthError("wrong email or password")
    return user
