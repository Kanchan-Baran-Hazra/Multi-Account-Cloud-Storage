from dataclasses import dataclass, fields
from typing import Optional


@dataclass
class FileRecord:
    id: int
    user_id: int
    name: str
    size: int
    sha256: str
    chunk_size: int
    folder: str = "/"
    mime: Optional[str] = None
    ext: Optional[str] = None
    chunk_count: int = 0
    status: str = "uploading"
    progress: float = 0.0
    error: Optional[str] = None
    stored_bytes: int = 0
    created_at: Optional[str] = None

    @classmethod
    def from_row(cls, row: dict) -> "FileRecord":
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in row.items() if k in names})

    def public(self) -> dict:
        return {"id": self.id, "name": self.name, "folder": self.folder, "mime": self.mime, "ext": self.ext,
                "size": self.size, "stored_bytes": self.stored_bytes, "chunk_count": self.chunk_count,
                "status": self.status, "progress": self.progress, "error": self.error,
                "sha256": self.sha256, "created_at": self.created_at}
