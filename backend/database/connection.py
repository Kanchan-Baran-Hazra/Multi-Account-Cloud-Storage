"""SQLite connection management."""
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from backend import config

_lock = threading.RLock()  # SQLite allows one writer; serialize access from worker threads
_SCHEMA = Path(__file__).with_name("schema.sql")


def get_connection() -> sqlite3.Connection:
    config.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DATABASE_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def db():
    """Short transaction: commits on success, rolls back on error. Do not nest."""
    with _lock:
        conn = get_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_db() -> None:
    with db() as conn:
        conn.executescript(_SCHEMA.read_text(encoding="utf-8"))
