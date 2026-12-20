from dataclasses import dataclass, fields
from typing import Optional

from backend import config

UNLIMITED = 1 << 60


def free_bytes(row: dict) -> int:
    """Free space of an account row (works on partial dicts). Unknown/unlimited quota counts as huge."""
    if row.get("quota_total") is None:
        return UNLIMITED
    return max(0, row["quota_total"] - row.get("quota_used", 0))


@dataclass
class Account:
    id: int
    user_id: int
    provider: str
    email: str
    display_name: Optional[str] = None
    quota_total: Optional[int] = None
    quota_used: int = 0
    status: str = "active"
    fail_count: int = 0
    last_error: Optional[str] = None
    created_at: Optional[str] = None

    @classmethod
    def from_row(cls, row: dict) -> "Account":
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in row.items() if k in names})

    @property
    def free_bytes(self) -> int:
        if self.quota_total is None:
            return UNLIMITED
        return max(0, self.quota_total - self.quota_used)

    def public(self, app_bytes: int = 0, app_chunks: int = 0) -> dict:
        """Safe-to-send view: never includes tokens or local paths."""
        return {"id": self.id, "provider": self.provider, "email": self.email,
                "display_name": self.display_name or self.email, "quota_total": self.quota_total,
                "quota_used": self.quota_used, "free": None if self.quota_total is None else self.free_bytes,
                "status": self.status, "last_error": self.last_error, "app_bytes": app_bytes,
                "app_chunks": app_chunks, "created_at": self.created_at}
