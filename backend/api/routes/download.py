import hashlib
import logging
import re
from typing import Iterator, Optional, Tuple
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response, StreamingResponse

from backend.api.dependencies import get_media_user
from backend.database import metadata_manager as meta
from backend.storage_engine import streaming_engine

log = logging.getLogger(__name__)
router = APIRouter(prefix="/files", tags=["download"])


def parse_range(header: Optional[str], size: int) -> Optional[Tuple[int, int]]:
    """Parse a single 'bytes=a-b' range. None = serve everything. Raises 416 if unsatisfiable."""
    if not header:
        return None
    m = re.fullmatch(r"\s*bytes=(\d*)-(\d*)\s*", header)
    if not m or (m.group(1) == "" and m.group(2) == ""):
        return None  # malformed or multi-range: ignore and send the whole file
    s, e = m.groups()
    if s == "":
        n = int(e)
        if n == 0:
            raise HTTPException(416, "unsatisfiable range", headers={"Content-Range": f"bytes */{size}"})
        start, end = max(size - n, 0), size - 1
    else:
        start, end = int(s), (int(e) if e else size - 1)
    end = min(end, size - 1)
    if start >= size or start > end:
        raise HTTPException(416, "unsatisfiable range", headers={"Content-Range": f"bytes */{size}"})
    return start, end


def _verified(file: dict, body: Iterator[bytes]) -> Iterator[bytes]:
    """For whole-file reads, also check the whole-file checksum as the bytes go by."""
    h = hashlib.sha256()
    for block in body:
        h.update(block)
        yield block
    if h.hexdigest() != file["sha256"]:
        log.error("whole-file checksum mismatch while serving file %s", file["id"])


def load_file(user: dict, file_id: int) -> dict:
    file = meta.get_file(file_id, user["id"])
    if not file or file["status"] == "deleting":
        raise HTTPException(404, "file not found")
    if file["status"] != "complete":
        raise HTTPException(409, f"file is {file['status']}, not ready yet")
    return file


def range_response(request: Request, file: dict, disposition: str, media_type: Optional[str] = None,
                   extra_headers: Optional[dict] = None) -> Response:
    size = file["size"]
    headers = {"Accept-Ranges": "bytes", "X-Content-Type-Options": "nosniff",
               "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(file['name'])}"}
    headers.update(extra_headers or {})
    media_type = media_type or file["mime"] or "application/octet-stream"
    if size == 0:
        return Response(b"", media_type=media_type, headers=headers)
    rng = parse_range(request.headers.get("range"), size)
    if rng is None:
        headers["Content-Length"] = str(size)
        body = _verified(file, streaming_engine.iter_range(file["id"], 0, size - 1))
        return StreamingResponse(body, status_code=200, media_type=media_type, headers=headers)
    start, end = rng
    headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    headers["Content-Length"] = str(end - start + 1)
    return StreamingResponse(streaming_engine.iter_range(file["id"], start, end), status_code=206,
                             media_type=media_type, headers=headers)


@router.get("/{file_id}/download")
def download(file_id: int, request: Request, user: dict = Depends(get_media_user)):
    return range_response(request, load_file(user, file_id), "attachment")


@router.get("/{file_id}/stream")
def stream(file_id: int, request: Request, user: dict = Depends(get_media_user)):
    """Inline playback with HTTP Range support (video seeking)."""
    return range_response(request, load_file(user, file_id), "inline")
