from fastapi import APIRouter, Depends, HTTPException, Request

from backend.api.dependencies import get_media_user
from backend.api.routes.download import load_file, range_response

router = APIRouter(prefix="/files", tags=["preview"])

MAX_TEXT_PREVIEW = 2 * 1024 * 1024


@router.get("/{file_id}/preview")
def preview(file_id: int, request: Request, user: dict = Depends(get_media_user)):
    """Inline preview for images, PDF, audio, video and text. Other types: download instead."""
    file = load_file(user, file_id)
    mime = file["mime"] or ""
    extra = {"Content-Security-Policy": "sandbox"}  # previewed content can never run scripts on our origin
    if mime == "application/pdf":  # browsers' PDF viewers refuse to run inside a CSP sandbox
        return range_response(request, file, "inline")
    if mime.startswith(("image/", "video/", "audio/")):
        return range_response(request, file, "inline", extra_headers=extra)
    if mime.startswith("text/") or mime in ("application/json", "application/xml"):
        if file["size"] > MAX_TEXT_PREVIEW:
            raise HTTPException(413, "text file too large to preview; download it instead")
        return range_response(request, file, "inline", "text/plain; charset=utf-8", extra)
    raise HTTPException(415, f"no preview for {mime or 'this file type'}; download it instead")
