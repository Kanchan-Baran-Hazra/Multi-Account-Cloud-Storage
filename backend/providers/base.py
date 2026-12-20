"""Interface every storage backend (Google Drive, local folder, ...) implements."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class Quota:
    total: Optional[int]  # None = unlimited / unknown
    used: int


class StorageProvider(ABC):
    @abstractmethod
    def upload_chunk(self, name: str, data: bytes) -> str:
        """Store bytes; return a remote id."""

    @abstractmethod
    def download_chunk(self, remote_id: str) -> bytes: ...

    @abstractmethod
    def delete_chunk(self, remote_id: str) -> None: ...

    @abstractmethod
    def get_metadata(self, remote_id: str) -> dict: ...

    @abstractmethod
    def get_quota(self) -> Quota: ...
