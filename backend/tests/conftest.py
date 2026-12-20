import os
import shutil
import tempfile

_tmp = tempfile.mkdtemp(prefix="mcs_test_")
os.environ.update(
    DATABASE_PATH=f"{_tmp}/test.db", TEMP_CHUNK_DIR=f"{_tmp}/temp", LOCAL_ACCOUNTS_DIR=f"{_tmp}/accounts",
    CHUNK_SIZE_MB="0.25", RETRY_BASE_DELAY="0.001", SECRET_KEY="test-secret-key-for-tests-only-123456",
    ACCOUNT_RESERVE_MB="0", DEV_MODE="true", REPLICATION_FACTOR="1", ENCRYPTION_KEY="",
)

import pytest  # noqa: E402

from backend import config  # noqa: E402
from backend.database import metadata_manager as meta  # noqa: E402
from backend.database.connection import db, init_db  # noqa: E402
from backend.storage_manager import download_manager  # noqa: E402

TABLES = ["chunk_locations", "storage_chunks", "upload_sessions", "files", "folders", "storage_accounts", "users"]


@pytest.fixture(autouse=True)
def fresh_state():
    init_db()
    with db() as c:
        for t in TABLES:
            c.execute(f"DELETE FROM {t}")
    shutil.rmtree(config.LOCAL_ACCOUNTS_DIR, ignore_errors=True)
    download_manager.cache.clear()
    yield


@pytest.fixture
def user_id():
    return meta.create_user("t@example.com", "x", "y")
