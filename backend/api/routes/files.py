from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.api.dependencies import get_current_user
from backend.services import file_service, storage_service

router = APIRouter(prefix="/files", tags=["files"])


class FolderIn(BaseModel):
    path: str


class FileUpdate(BaseModel):
    name: Optional[str] = None
    folder: Optional[str] = None


def _guard(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except file_service.FileServiceError as exc:
        status = 404 if "not found" in str(exc) else 400
        raise HTTPException(status, str(exc))


@router.get("")
def list_files(folder: str = "/", q: Optional[str] = None, sort: str = "created_at", order: str = "desc",
               user: dict = Depends(get_current_user)):
    return _guard(file_service.list_directory, user["id"], folder, q, sort, order)


@router.post("/folders", status_code=201)
def create_folder(body: FolderIn, user: dict = Depends(get_current_user)):
    return {"path": _guard(file_service.create_folder, user["id"], body.path)}


@router.get("/{file_id}")
def get_file(file_id: int, user: dict = Depends(get_current_user)):
    return file_service.public(_guard(file_service.get_file, user["id"], file_id))


@router.patch("/{file_id}")
def update_file(file_id: int, body: FileUpdate, user: dict = Depends(get_current_user)):
    return _guard(file_service.update_file, user["id"], file_id, body.name, body.folder)


@router.delete("/{file_id}")
def delete_file(file_id: int, user: dict = Depends(get_current_user)):
    leftover = _guard(storage_service.delete_file, user["id"], file_id)
    return {"ok": True, "undeleted_remote_chunks": leftover}


@router.post("/{file_id}/verify")
def verify(file_id: int, user: dict = Depends(get_current_user)):
    return _guard(storage_service.verify_file, user["id"], file_id)


@router.post("/{file_id}/retry")
def retry_upload(file_id: int, user: dict = Depends(get_current_user)):
    return file_service.public(_guard(storage_service.retry_upload, user["id"], file_id))
