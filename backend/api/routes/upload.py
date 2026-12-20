import hashlib

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from backend.api.dependencies import get_current_user
from backend.services import file_service, storage_service
from backend.storage_manager import upload_manager

router = APIRouter(prefix="/files", tags=["upload"])


def _save(upload: UploadFile, dest) -> str:
    h = hashlib.sha256()
    with open(dest, "wb") as out:
        while True:
            block = upload.file.read(1 << 20)
            if not block:
                break
            out.write(block)
            h.update(block)
    return h.hexdigest()


@router.post("/upload", status_code=202)
async def upload(file: UploadFile = File(...), folder: str = Form("/"), user: dict = Depends(get_current_user)):
    """Saves the upload to a temp file, then stores it across accounts in the background.
    Poll GET /files/{id} for progress."""
    temp = storage_service.new_temp_path()
    try:
        sha = await run_in_threadpool(_save, file, temp)
        row, dup = await run_in_threadpool(storage_service.start_upload, user["id"], temp, file.filename or "file",
                                           folder, sha)
    except upload_manager.NoAccountsError as exc:
        raise HTTPException(400, str(exc))
    except file_service.FileServiceError as exc:
        temp.unlink(missing_ok=True)
        raise HTTPException(400, str(exc))
    return {"file": file_service.public(row), "deduplicated": dup}
