from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.api.dependencies import get_current_user
from backend.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


class Credentials(BaseModel):
    email: str
    password: str


def _session(user: dict) -> dict:
    return {"token": auth_service.create_token(user["id"]), "user": {"id": user["id"], "email": user["email"]}}


@router.post("/register")
def register(body: Credentials):
    try:
        return _session(auth_service.register(body.email, body.password))
    except auth_service.AuthError as exc:
        raise HTTPException(400, str(exc))


@router.post("/login")
def login(body: Credentials):
    try:
        return _session(auth_service.login(body.email, body.password))
    except auth_service.AuthError as exc:
        raise HTTPException(401, str(exc))


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"id": user["id"], "email": user["email"]}
