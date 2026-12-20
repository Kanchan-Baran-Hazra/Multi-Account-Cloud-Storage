"""A folder on disk that behaves like a storage account. For development and tests (no Google needed)."""
import os
import uuid
from pathlib import Path
from typing import Optional

from backend.providers.base import Quota, StorageProvider


class LocalFolderProvider(StorageProvider):
    def __init__(self, folder, quota_total: Optional[int] = None):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.quota_total = quota_total

    def _path(self, remote_id: str) -> Path:
        if "/" in remote_id or "\\" in remote_id or remote_id.startswith("."):
            raise ValueError("bad remote id")
        return self.folder / remote_id

    def upload_chunk(self, name: str, data: bytes) -> str:
        remote_id = f"{uuid.uuid4().hex}.chunk"
        tmp = self._path(remote_id + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, self._path(remote_id))
        return remote_id

    def download_chunk(self, remote_id: str) -> bytes:
        return self._path(remote_id).read_bytes()

    def delete_chunk(self, remote_id: str) -> None:
        try:
            self._path(remote_id).unlink()
        except FileNotFoundError:
            pass

    def get_metadata(self, remote_id: str) -> dict:
        st = self._path(remote_id).stat()
        return {"id": remote_id, "size": st.st_size, "modified": st.st_mtime}

    def get_quota(self) -> Quota:
        used = sum(p.stat().st_size for p in self.folder.glob("*.chunk"))
        return Quota(total=self.quota_total, used=used)
