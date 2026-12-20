CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    salt          TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS storage_accounts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider      TEXT NOT NULL,                 -- 'google_drive' | 'local'
    email         TEXT NOT NULL,
    display_name  TEXT,
    token_json    TEXT,                          -- OAuth credentials (google_drive)
    local_path    TEXT,                          -- folder (local)
    remote_folder TEXT,                          -- Drive folder id that holds our chunks
    quota_total   INTEGER,                       -- NULL = unlimited / unknown
    quota_used    INTEGER NOT NULL DEFAULT 0,
    status        TEXT NOT NULL DEFAULT 'active',-- 'active' | 'error'
    fail_count    INTEGER NOT NULL DEFAULT 0,
    last_error    TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (user_id, provider, email)
);

CREATE TABLE IF NOT EXISTS files (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    folder      TEXT NOT NULL DEFAULT '/',
    mime        TEXT,
    ext         TEXT,
    size        INTEGER NOT NULL,
    sha256      TEXT NOT NULL,
    chunk_size  INTEGER NOT NULL,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    status      TEXT NOT NULL DEFAULT 'uploading', -- uploading | complete | failed | deleting
    progress    REAL NOT NULL DEFAULT 0,
    error       TEXT,
    temp_path   TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_files_user_folder ON files(user_id, folder);

CREATE TABLE IF NOT EXISTS storage_chunks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id         INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    idx             INTEGER NOT NULL,
    original_offset INTEGER NOT NULL,
    original_size   INTEGER NOT NULL,
    stored_size     INTEGER NOT NULL,
    compressed      INTEGER NOT NULL DEFAULT 0,
    encrypted       INTEGER NOT NULL DEFAULT 0,
    sha256          TEXT NOT NULL,   -- of the original bytes
    stored_sha256   TEXT NOT NULL,   -- of the bytes actually uploaded
    UNIQUE (file_id, idx)
);

-- a chunk may live in several places (replication), hence a separate location_id
CREATE TABLE IF NOT EXISTS chunk_locations (
    location_id INTEGER PRIMARY KEY AUTOINCREMENT,
    chunk_id    INTEGER NOT NULL REFERENCES storage_chunks(id) ON DELETE CASCADE,
    account_id  INTEGER NOT NULL REFERENCES storage_accounts(id) ON DELETE CASCADE,
    remote_id   TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'ok',
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_locations_chunk ON chunk_locations(chunk_id);
CREATE INDEX IF NOT EXISTS idx_locations_account ON chunk_locations(account_id);

CREATE TABLE IF NOT EXISTS upload_sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id     INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    status      TEXT NOT NULL DEFAULT 'running',
    chunks_done INTEGER NOT NULL DEFAULT 0,
    chunks_total INTEGER NOT NULL DEFAULT 0,
    error       TEXT,
    started_at  TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS folders (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    path    TEXT NOT NULL,
    UNIQUE (user_id, path)
);
