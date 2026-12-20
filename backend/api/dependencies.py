from typing import Optional

from fastapi import Header, HTTPException, Query

from backend.database import metadata_manager as meta
from backend.services import auth_service


def _user_from_token(token: Optional[str]) -> dict:
    if not token:
        raise HTTPException(401, "sign in required")
    try:
        user = meta.get_user(auth_service.decode_token(token))
    except auth_service.AuthError as exc:
        raise HTTPException(401, str(exc))
    if not user:
        raise HTTPException(401, "user no longer exists")
    return user


def get_current_user(authorization: Optional[str] = Header(None)) -> dict:
    token = authorization[7:] if authorization and authorization.lower().startswith("bearer ") else None
    return _user_from_token(token)


def get_media_user(authorization: Optional[str] = Header(None), token: Optional[str] = Query(None)) -> dict:
    """Like get_current_user, but also accepts ?token= because <video>/<img>/<iframe> cannot send headers."""
    bearer = authorization[7:] if authorization and authorization.lower().startswith("bearer ") else None
    return _user_from_token(bearer or token)
