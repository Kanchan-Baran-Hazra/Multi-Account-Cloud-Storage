"""Central configuration. Values come from environment variables / the .env file in the project root."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _path(name: str, default: str) -> Path:
    p = Path(os.getenv(name, default))
    return p if p.is_absolute() else ROOT / p


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


# --- paths ---
DATABASE_PATH = _path("DATABASE_PATH", "storage.db")
TEMP_DIR = _path("TEMP_CHUNK_DIR", "temp_chunks")
LOCAL_ACCOUNTS_DIR = _path("LOCAL_ACCOUNTS_DIR", "local_accounts")

# --- security ---
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")
TOKEN_EXPIRE_HOURS = int(os.getenv("TOKEN_EXPIRE_HOURS", "72"))
ENCRYPTION_KEY = os.getenv(
    "ENCRYPTION_KEY", ""
).strip()  # base64 of 32 random bytes; empty = encryption off

# --- Google OAuth ---
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.getenv(
    "GOOGLE_REDIRECT_URI", "http://localhost:8000/accounts/callback"
)
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
CORS_ORIGINS = [
    o.strip() for o in os.getenv("CORS_ORIGINS", FRONTEND_URL).split(",") if o.strip()
]

# --- storage engine ---
CHUNK_SIZE = max(1024, int(float(os.getenv("CHUNK_SIZE_MB", "8")) * 1024 * 1024))
COMPRESSION_LEVEL = int(os.getenv("COMPRESSION_LEVEL", "3"))
REPLICATION_FACTOR = max(1, int(os.getenv("REPLICATION_FACTOR", "1")))
ACCOUNT_RESERVE_BYTES = int(float(os.getenv("ACCOUNT_RESERVE_MB", "100")) * 1024 * 1024)
CACHE_BYTES = int(float(os.getenv("CHUNK_CACHE_MB", "64")) * 1024 * 1024)

# --- reliability ---
RETRY_ATTEMPTS = int(os.getenv("RETRY_ATTEMPTS", "4"))
RETRY_BASE_DELAY = float(os.getenv("RETRY_BASE_DELAY", "1.0"))
ACCOUNT_FAILURE_THRESHOLD = int(os.getenv("ACCOUNT_FAILURE_THRESHOLD", "3"))
UPLOAD_WORKERS = int(os.getenv("UPLOAD_WORKERS", "2"))

# --- misc ---
DEV_MODE = _bool("DEV_MODE", True)  # enables "local folder" test accounts
