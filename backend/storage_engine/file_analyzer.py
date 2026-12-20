"""Detect MIME type, extension and size."""
import mimetypes
import os
from dataclasses import dataclass

for _ext, _mime in ((".mkv", "video/x-matroska"), (".webm", "video/webm"), (".m4v", "video/mp4"),
                    (".opus", "audio/ogg"), (".webp", "image/webp"), (".zst", "application/zstd")):
    mimetypes.add_type(_mime, _ext)

_MAGIC = [(b"%PDF", "application/pdf"), (b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg"),
          (b"GIF8", "image/gif"), (b"PK\x03\x04", "application/zip"), (b"\x1f\x8b", "application/gzip"),
          (b"7z\xbc\xaf\x27\x1c", "application/x-7z-compressed"), (b"RIFF", "application/octet-stream")]


@dataclass
class FileInfo:
    name: str
    ext: str
    mime: str
    size: int


def _sniff(head: bytes):
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return "video/mp4"
    for magic, mime in _MAGIC:
        if head.startswith(magic):
            return mime
    return None


def analyze_file(path, filename: str = None) -> FileInfo:
    name = filename or os.path.basename(path)
    ext = os.path.splitext(name)[1].lower().lstrip(".")
    mime, _ = mimetypes.guess_type(name)
    if not mime:
        with open(path, "rb") as f:
            mime = _sniff(f.read(16))
    return FileInfo(name=name, ext=ext, mime=mime or "application/octet-stream", size=os.path.getsize(path))
