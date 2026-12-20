from fastapi import APIRouter, Depends

from backend.api.dependencies import get_current_user
from backend.services import storage_service

router = APIRouter(prefix="/storage", tags=["storage"])


@router.get("/summary")
def summary(refresh: bool = False, user: dict = Depends(get_current_user)):
    return storage_service.summary(user["id"], refresh)
