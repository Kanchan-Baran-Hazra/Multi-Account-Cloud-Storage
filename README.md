# Pooled Drive: Multi-Account Cloud Storage

Live link:https://multi-account-cloud-storage.onrender.com

**Goal:** connect several Google accounts and use all of their Drive storage together as one pool.

A file you upload is analyzed, optionally compressed (Zstandard, per chunk), split into chunks, checksummed (SHA-256), and each chunk is placed on the connected account with the most free space. SQLite records where every chunk lives. Opening a file fetches only the chunks it needs, so videos can seek (HTTP Range requests) without downloading the whole file.

```
upload -> temp file -> split into chunks -> compress -> (encrypt) -> pick account per chunk
       -> upload (resumable, retried, fails over to another account) -> save locations in SQLite
open   -> map byte range to chunks -> download those chunks -> verify -> decrypt -> decompress -> bytes
```

## Run it (Windows PowerShell; on Linux/macOS use `source .venv/bin/activate`)

```powershell
cd multi_account_cloud_storage
python -m venv .venv
.venv\Scripts\activate
pip install -r backend\requirements.txt
uvicorn backend.main:app --reload            # API on http://localhost:8000  (docs at /docs)
```
In a second terminal:
```powershell
cd frontend
npm install
npm run dev                                   # UI on http://localhost:5173
```
Open http://localhost:5173, create an account, go to **Accounts**.

**Try it with no Google setup:** on the Accounts page open "Try it without Google" and add 2-3 test accounts. They are folders under `local_accounts/` that behave like Drive accounts. Upload files and watch them spread across the pool.

## Connect real Google accounts
1. Google Cloud Console: create a project and enable the **Google Drive API**.
2. OAuth consent screen: set it to External and add each Google account you want to connect as a **test user** (while the app is in Testing).
3. Credentials: create an **OAuth client ID** of type *Web application*. Authorized redirect URI: `http://localhost:8000/accounts/callback`.
4. Put the client ID and secret in `.env` (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`), restart the backend.
5. Accounts page > **Connect a Google account**. Repeat for each account (pick a different Google account each time).

The app uses the `drive.file` scope: it can only see the `MultiCloudStorage` folder and files it created, never the rest of your Drive.

Note: the Google flow was written to the documented API but could not be exercised against Google here. Everything else is covered by tests.

## Tests
```powershell
pytest
```
37 tests cover chunking, compression, integrity, metadata, distribution across accounts, account failover, upload resume, replication, corruption detection, deletion, range reads (only the needed chunks are downloaded), and the full HTTP API.

## What is where
| Area | Files |
|---|---|
| Engine | `backend/storage_engine/`: chunking, compression, integrity, encryption, reconstruction, streaming |
| Managers | `backend/storage_manager/`: upload, download, placement, accounts, retry, cleanup |
| Google Drive | `backend/providers/google_drive/`: OAuth, client, adapter, resumable upload |
| Dev provider | `backend/providers/local_adapter.py` (folder acting as an account) |
| Database | `backend/database/`: `schema.sql`, `connection.py`, `metadata_manager.py` |
| API | `backend/api/routes/`: auth, accounts, storage, upload, files, download, preview |
| Frontend | `frontend/src/`: pages (Overview, Files, Accounts), components, API client |

## API summary
`POST /auth/register|login`, `GET /auth/me` | `GET /accounts`, `GET /accounts/connect`, `GET /accounts/callback`, `POST /accounts/{id}/refresh`, `DELETE /accounts/{id}` | `GET /storage/summary` | `POST /files/upload`, `GET /files?folder=&q=&sort=&order=`, `GET|PATCH|DELETE /files/{id}`, `GET /files/{id}/download|stream|preview`, `POST /files/{id}/verify|retry`, `POST /files/folders`.

## Behaviour worth knowing
- **Placement:** the healthy account with the most free space that fits the chunk, keeping `ACCOUNT_RESERVE_MB` spare. If an account errors, the chunk fails over to another one. After 3 failures an account is marked "needs attention" and skipped until you press Refresh on it.
- **Resume:** if an upload fails or the server restarts, finished chunks are kept; press Retry (or just restart the server) and only the missing chunks are uploaded.
- **Duplicates:** uploading byte-identical content again is detected and not stored twice.
- **Replication:** `REPLICATION_FACTOR=2` stores each chunk on two different accounts; reads fall back to the other copy if one is missing or corrupt.
- **Encryption:** set `ENCRYPTION_KEY` (`python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"`) before uploading. AES-256-GCM per chunk. Files stored without a key stay readable; if you lose the key, encrypted files are unrecoverable.
- **Disconnecting an account** that holds chunks is refused unless you confirm, because files could become unreadable (unless replicated).
- Background work uses a thread pool. When you outgrow it, swap `services/job_runner.py` for Celery + Redis; nothing else needs to change.

## Deploy (Ubuntu + Nginx)
See `deploy/`: `multicloud.service` (systemd), `nginx.conf` (static frontend + `/api` proxy tuned for streaming), `backup.sh` (daily SQLite backup).
1. `npm run build` in `frontend/`, copy `dist/` to `/var/www/multicloud`.
2. Set in `.env`: `DEV_MODE=false`, a long `SECRET_KEY`, `FRONTEND_URL=https://your-domain`, `GOOGLE_REDIRECT_URI=https://your-domain/accounts/callback`, and add that redirect URI in Google Cloud.
3. Enable the service, the nginx site, then `certbot --nginx` for HTTPS.
4. Run a single uvicorn worker (the upload job queue and chunk cache are per-process). Move to MySQL later by replacing `database/connection.py` and the SQL in `metadata_manager.py`.
