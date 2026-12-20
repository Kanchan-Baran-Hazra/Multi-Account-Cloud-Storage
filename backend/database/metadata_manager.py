"""All SQL lives here: users, accounts, files, chunks, locations, sessions, folders."""
from typing import Optional

from backend.database.connection import db

ACCOUNT_FIELDS = {"display_name", "token_json", "quota_total", "quota_used", "status",
                  "fail_count", "last_error", "remote_folder"}
FILE_FIELDS = {"name", "folder", "status", "progress", "error", "chunk_count", "temp_path", "mime", "ext"}
SORT_FIELDS = {"name", "size", "created_at", "mime"}


def _row(r):
    return dict(r) if r is not None else None


def _rows(rs):
    return [dict(r) for r in rs]


# ------------------------------------------------------------------ users
def create_user(email: str, password_hash: str, salt: str) -> int:
    with db() as c:
        return c.execute("INSERT INTO users(email, password_hash, salt) VALUES(?,?,?)",
                         (email, password_hash, salt)).lastrowid


def get_user(user_id: int) -> Optional[dict]:
    with db() as c:
        return _row(c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())


def get_user_by_email(email: str) -> Optional[dict]:
    with db() as c:
        return _row(c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone())


# --------------------------------------------------------------- accounts
def add_account(user_id, provider, email, display_name=None, token_json=None, local_path=None,
                quota_total=None, quota_used=0, remote_folder=None) -> int:
    """Insert, or refresh tokens/quota if this account was connected before."""
    with db() as c:
        c.execute(
            """INSERT INTO storage_accounts
               (user_id, provider, email, display_name, token_json, local_path, quota_total, quota_used, remote_folder)
               VALUES (?,?,?,?,?,?,?,?,?)
               ON CONFLICT(user_id, provider, email) DO UPDATE SET
                 display_name=excluded.display_name,
                 token_json=COALESCE(excluded.token_json, token_json),
                 quota_total=excluded.quota_total, quota_used=excluded.quota_used,
                 remote_folder=COALESCE(excluded.remote_folder, remote_folder),
                 status='active', fail_count=0, last_error=NULL""",
            (user_id, provider, email, display_name, token_json, local_path, quota_total, quota_used, remote_folder))
        return c.execute("SELECT id FROM storage_accounts WHERE user_id=? AND provider=? AND email=?",
                         (user_id, provider, email)).fetchone()["id"]


def list_accounts(user_id: int) -> list:
    with db() as c:
        return _rows(c.execute("SELECT * FROM storage_accounts WHERE user_id=? ORDER BY id", (user_id,)))


def get_account(account_id: int, user_id: Optional[int] = None) -> Optional[dict]:
    with db() as c:
        if user_id is None:
            return _row(c.execute("SELECT * FROM storage_accounts WHERE id=?", (account_id,)).fetchone())
        return _row(c.execute("SELECT * FROM storage_accounts WHERE id=? AND user_id=?",
                              (account_id, user_id)).fetchone())


def update_account(account_id: int, **fields) -> None:
    fields = {k: v for k, v in fields.items() if k in ACCOUNT_FIELDS}
    if not fields:
        return
    sets = ", ".join(f"{k}=?" for k in fields)
    with db() as c:
        c.execute(f"UPDATE storage_accounts SET {sets} WHERE id=?", (*fields.values(), account_id))


def add_account_usage(account_id: int, delta: int) -> None:
    with db() as c:
        c.execute("UPDATE storage_accounts SET quota_used = MAX(0, quota_used + ?) WHERE id=?", (delta, account_id))


def record_account_failure(account_id: int, error: str, threshold: int) -> None:
    with db() as c:
        c.execute("""UPDATE storage_accounts SET fail_count = fail_count + 1, last_error = ?,
                     status = CASE WHEN fail_count + 1 >= ? THEN 'error' ELSE status END WHERE id=?""",
                  (error[:500], threshold, account_id))


def reset_account_health(account_id: int) -> None:
    with db() as c:
        c.execute("UPDATE storage_accounts SET fail_count=0, status='active', last_error=NULL WHERE id=?",
                  (account_id,))


def delete_account(account_id: int) -> None:
    with db() as c:
        c.execute("DELETE FROM storage_accounts WHERE id=?", (account_id,))


def account_chunk_count(account_id: int) -> int:
    with db() as c:
        return c.execute("SELECT COUNT(*) n FROM chunk_locations WHERE account_id=?", (account_id,)).fetchone()["n"]


def account_usage_by_app(user_id: int) -> dict:
    """Bytes/chunks this app stores per account: {account_id: {chunks, bytes}}."""
    with db() as c:
        rows = c.execute(
            """SELECT l.account_id, COUNT(*) chunks, COALESCE(SUM(k.stored_size),0) bytes
               FROM chunk_locations l JOIN storage_chunks k ON k.id=l.chunk_id
               JOIN storage_accounts a ON a.id=l.account_id WHERE a.user_id=? GROUP BY l.account_id""",
            (user_id,)).fetchall()
    return {r["account_id"]: {"chunks": r["chunks"], "bytes": r["bytes"]} for r in rows}


# ------------------------------------------------------------------ files
def create_file(user_id, name, mime, ext, size, sha256, chunk_size, folder="/", temp_path=None) -> int:
    with db() as c:
        return c.execute(
            """INSERT INTO files(user_id, name, folder, mime, ext, size, sha256, chunk_size, temp_path)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (user_id, name, folder, mime, ext, size, sha256, chunk_size, temp_path)).lastrowid


_FILE_SELECT = """SELECT f.*, (SELECT COALESCE(SUM(stored_size),0) FROM storage_chunks WHERE file_id=f.id) AS stored_bytes
                  FROM files f"""


def get_file(file_id: int, user_id: Optional[int] = None) -> Optional[dict]:
    with db() as c:
        if user_id is None:
            return _row(c.execute(_FILE_SELECT + " WHERE f.id=?", (file_id,)).fetchone())
        return _row(c.execute(_FILE_SELECT + " WHERE f.id=? AND f.user_id=?", (file_id, user_id)).fetchone())


def list_files(user_id: int, folder: Optional[str] = None, q: Optional[str] = None,
               sort: str = "created_at", order: str = "desc") -> list:
    sort = sort if sort in SORT_FIELDS else "created_at"
    direction = "ASC" if str(order).lower() == "asc" else "DESC"
    sql = _FILE_SELECT + " WHERE f.user_id=? AND f.status!='deleting'"
    params: list = [user_id]
    if q:  # a search looks in every folder
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        sql += " AND f.name LIKE ? ESCAPE '\\'"
        params.append(f"%{escaped}%")
    elif folder is not None:
        sql += " AND f.folder=?"
        params.append(folder)
    collate = " COLLATE NOCASE" if sort in ("name", "mime") else ""
    sql += f" ORDER BY f.{sort}{collate} {direction}, f.id DESC"
    with db() as c:
        return _rows(c.execute(sql, params))


def update_file(file_id: int, **fields) -> None:
    fields = {k: v for k, v in fields.items() if k in FILE_FIELDS}
    if not fields:
        return
    sets = ", ".join(f"{k}=?" for k in fields)
    with db() as c:
        c.execute(f"UPDATE files SET {sets} WHERE id=?", (*fields.values(), file_id))


def delete_file(file_id: int) -> None:
    with db() as c:
        c.execute("DELETE FROM files WHERE id=?", (file_id,))


def find_duplicate(user_id: int, sha256: str, size: int) -> Optional[dict]:
    with db() as c:
        return _row(c.execute(_FILE_SELECT + " WHERE f.user_id=? AND f.sha256=? AND f.size=? AND f.status='complete' LIMIT 1",
                              (user_id, sha256, size)).fetchone())


def files_with_status(status: str) -> list:
    with db() as c:
        return _rows(c.execute("SELECT * FROM files WHERE status=?", (status,)))


def file_totals(user_id: int) -> dict:
    with db() as c:
        r = c.execute(
            """SELECT COUNT(*) n, COALESCE(SUM(size),0) bytes,
               COALESCE(SUM((SELECT SUM(stored_size) FROM storage_chunks WHERE file_id=files.id)),0) stored
               FROM files WHERE user_id=? AND status='complete'""", (user_id,)).fetchone()
    return {"files": r["n"], "bytes": r["bytes"], "stored_bytes": r["stored"]}


# ----------------------------------------------------------------- chunks
def add_chunk(file_id, idx, original_offset, original_size, stored_size, compressed, encrypted,
              sha256, stored_sha256) -> int:
    with db() as c:
        return c.execute(
            """INSERT INTO storage_chunks(file_id, idx, original_offset, original_size, stored_size,
               compressed, encrypted, sha256, stored_sha256) VALUES (?,?,?,?,?,?,?,?,?)""",
            (file_id, idx, original_offset, original_size, stored_size, int(compressed), int(encrypted),
             sha256, stored_sha256)).lastrowid


def get_chunks(file_id: int) -> list:
    """Chunks of a file in order."""
    with db() as c:
        return _rows(c.execute("SELECT * FROM storage_chunks WHERE file_id=? ORDER BY idx", (file_id,)))


def get_chunk(chunk_id: int) -> Optional[dict]:
    with db() as c:
        return _row(c.execute("SELECT * FROM storage_chunks WHERE id=?", (chunk_id,)).fetchone())


def completed_chunk_indices(file_id: int) -> set:
    with db() as c:
        rows = c.execute("""SELECT DISTINCT k.idx FROM storage_chunks k JOIN chunk_locations l ON l.chunk_id=k.id
                            WHERE k.file_id=? AND l.status='ok'""", (file_id,)).fetchall()
    return {r["idx"] for r in rows}


def delete_incomplete_chunks(file_id: int) -> None:
    with db() as c:
        c.execute("""DELETE FROM storage_chunks WHERE file_id=?
                     AND id NOT IN (SELECT chunk_id FROM chunk_locations)""", (file_id,))


# -------------------------------------------------------------- locations
def add_location(chunk_id: int, account_id: int, remote_id: str) -> int:
    with db() as c:
        return c.execute("INSERT INTO chunk_locations(chunk_id, account_id, remote_id) VALUES (?,?,?)",
                         (chunk_id, account_id, remote_id)).lastrowid


def get_locations(chunk_id: int) -> list:
    with db() as c:
        return _rows(c.execute(
            """SELECT l.location_id, l.chunk_id, l.account_id, l.remote_id, a.status AS account_status, a.fail_count
               FROM chunk_locations l JOIN storage_accounts a ON a.id=l.account_id
               WHERE l.chunk_id=? AND l.status='ok'""", (chunk_id,)))


def get_file_locations(file_id: int) -> list:
    with db() as c:
        return _rows(c.execute(
            """SELECT l.location_id, l.account_id, l.remote_id, k.stored_size FROM chunk_locations l
               JOIN storage_chunks k ON k.id=l.chunk_id WHERE k.file_id=?""", (file_id,)))


def mark_location(location_id: int, status: str) -> None:
    with db() as c:
        c.execute("UPDATE chunk_locations SET status=? WHERE location_id=?", (status, location_id))


def delete_locations_for_account(account_id: int) -> None:
    with db() as c:
        c.execute("DELETE FROM chunk_locations WHERE account_id=?", (account_id,))


# --------------------------------------------------------------- sessions
def create_session(file_id: int, total: int) -> int:
    with db() as c:
        return c.execute("INSERT INTO upload_sessions(file_id, chunks_total) VALUES (?,?)",
                         (file_id, total)).lastrowid


def update_session(session_id: int, chunks_done: int, status: str = "running", error: Optional[str] = None) -> None:
    finished = "datetime('now')" if status != "running" else "NULL"
    with db() as c:
        c.execute(f"UPDATE upload_sessions SET chunks_done=?, status=?, error=?, finished_at={finished} WHERE id=?",
                  (chunks_done, status, error, session_id))


# ---------------------------------------------------------------- folders
def create_folder(user_id: int, path: str) -> None:
    with db() as c:
        c.execute("INSERT OR IGNORE INTO folders(user_id, path) VALUES (?,?)", (user_id, path))


def list_folder_paths(user_id: int) -> list:
    """Every folder path the user has: explicit folders plus folders that contain files."""
    with db() as c:
        a = [r["path"] for r in c.execute("SELECT path FROM folders WHERE user_id=?", (user_id,))]
        b = [r["folder"] for r in c.execute(
            "SELECT DISTINCT folder FROM files WHERE user_id=? AND status!='deleting'", (user_id,))]
    return sorted(set(a) | set(b))
