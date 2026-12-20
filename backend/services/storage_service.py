"""High-level operations that tie the engine, managers and database together."""
import logging
import os
import uuid
from pathlib import Path
from typing import Optional

from backend import config
from backend.database import metadata_manager as meta
from backend.models.account import Account
from backend.services import file_service, job_runner
from backend.storage_engine import file_analyzer, reconstruction_engine, streaming_engine
from backend.storage_engine.integrity_manager import IntegrityError, sha256_file
from backend.storage_manager import account_manager, cleanup, upload_manager

log = logging.getLogger(__name__)


def new_temp_path() -> Path:
    d = config.TEMP_DIR / "uploads"
    d.mkdir(parents=True, exist_ok=True)
    return d / uuid.uuid4().hex


def start_upload(user_id: int, temp_path, filename: str, folder: str = "/", sha256: Optional[str] = None):
    """Register an uploaded temp file and start storing it in the background.
    Returns (file_row, deduplicated)."""
    filename = file_service.clean_name(filename)
    folder = file_service.normalize_folder(folder)
    temp_path = str(temp_path)
    if not account_manager.usable_accounts(user_id):
        _remove(temp_path)
        raise upload_manager.NoAccountsError("connect at least one storage account before uploading")
    info = file_analyzer.analyze_file(temp_path, filename)
    sha256 = sha256 or sha256_file(temp_path)
    dup = meta.find_duplicate(user_id, sha256, info.size)
    if dup:  # identical content already stored: do not store it twice
        _remove(temp_path)
        return dup, True
    file_id = meta.create_file(user_id, info.name, info.mime, info.ext, info.size, sha256,
                               config.CHUNK_SIZE, folder, temp_path)
    job_runner.submit_upload(file_id, upload_manager.upload_file, user_id, temp_path)
    return meta.get_file(file_id), False


def retry_upload(user_id: int, file_id: int) -> dict:
    file = file_service.get_file(user_id, file_id)
    if file["status"] != "failed":
        raise file_service.FileServiceError("only failed uploads can be retried")
    if not file["temp_path"] or not os.path.exists(file["temp_path"]):
        raise file_service.FileServiceError("the original upload is gone; please upload the file again")
    meta.update_file(file_id, status="uploading", error=None)
    job_runner.submit_upload(file_id, upload_manager.upload_file, user_id, file["temp_path"])
    return meta.get_file(file_id)


def resume_interrupted_uploads() -> None:
    """Called at startup: continue uploads that were cut short by a restart."""
    for f in meta.files_with_status("uploading"):
        if f["temp_path"] and os.path.exists(f["temp_path"]):
            job_runner.submit_upload(f["id"], upload_manager.upload_file, f["user_id"], f["temp_path"])
        else:
            meta.update_file(f["id"], status="failed", error="upload interrupted and source file is gone")
    for f in meta.files_with_status("deleting"):
        cleanup.finish_delete(f["id"])


def delete_file(user_id: int, file_id: int) -> int:
    """Remove a file from every account. Returns the number of remote chunks that could not be deleted."""
    file = file_service.get_file(user_id, file_id)
    if file["status"] == "uploading" and job_runner.is_running(file_id):
        meta.update_file(file_id, status="deleting")  # the worker notices and cleans up itself
        return 0
    meta.update_file(file_id, status="deleting")
    return cleanup.finish_delete(file_id)


def restore_to_path(file_id: int, out_path) -> int:
    file = meta.get_file(file_id)
    return reconstruction_engine.reconstruct_file(streaming_engine.iter_file(file_id), out_path,
                                                  file["sha256"], file["size"])


def verify_file(user_id: int, file_id: int) -> dict:
    """Download every chunk and check the whole-file checksum."""
    file = file_service.get_file(user_id, file_id)
    if file["status"] != "complete":
        raise file_service.FileServiceError("file is not fully stored yet")
    import hashlib
    h, total = hashlib.sha256(), 0
    try:
        for data in streaming_engine.iter_file(file_id):
            h.update(data)
            total += len(data)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    ok = h.hexdigest() == file["sha256"] and total == file["size"]
    return {"ok": ok, "error": None if ok else "checksum mismatch"}


def summary(user_id: int, refresh: bool = False) -> dict:
    if refresh:
        for acc in meta.list_accounts(user_id):
            try:
                account_manager.refresh_quota(acc["id"])
            except Exception:
                pass
    usage = meta.account_usage_by_app(user_id)
    accounts = [Account.from_row(a).public(usage.get(a["id"], {}).get("bytes", 0), usage.get(a["id"], {}).get("chunks", 0))
                for a in meta.list_accounts(user_id)]
    limited = [a for a in accounts if a["quota_total"] is not None and a["status"] == "active"]
    totals = meta.file_totals(user_id)
    return {
        "accounts": accounts,
        "capacity": sum(a["quota_total"] for a in limited),
        "used": sum(a["quota_used"] for a in limited),
        "free": sum(a["free"] for a in limited),
        "has_unlimited": any(a["quota_total"] is None for a in accounts),
        "files": totals["files"], "logical_bytes": totals["bytes"], "stored_bytes": totals["stored_bytes"],
    }


def _remove(path) -> None:
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
