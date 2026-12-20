"""Connect accounts, build providers, keep quota and health up to date."""
import logging
import re

from backend import config
from backend.database import metadata_manager as meta
from backend.providers.base import StorageProvider
from backend.providers.local_adapter import LocalFolderProvider

log = logging.getLogger(__name__)


class AccountError(Exception):
    pass


class AccountInUseError(AccountError):
    def __init__(self, chunks: int):
        super().__init__(f"{chunks} stored chunks live on this account")
        self.chunks = chunks


def register_google_account(user_id: int, creds) -> int:
    from backend.providers.google_drive import auth as g_auth
    from backend.providers.google_drive.adapter import GoogleDriveProvider
    provider = GoogleDriveProvider(creds)
    info = provider.get_user_info()
    quota = provider.get_quota()
    folder_id = provider.ensure_folder()
    return meta.add_account(user_id, "google_drive", info["emailAddress"], info.get("displayName"),
                            token_json=g_auth.credentials_to_json(creds), quota_total=quota.total,
                            quota_used=quota.used, remote_folder=folder_id)


def register_local_account(user_id: int, name: str, quota_mb: int) -> int:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_") or "account"
    path = config.LOCAL_ACCOUNTS_DIR / f"user{user_id}_{slug}"
    path.mkdir(parents=True, exist_ok=True)
    return meta.add_account(user_id, "local", name, name, local_path=str(path), quota_total=quota_mb * 1024 * 1024)


def get_provider(account: dict) -> StorageProvider:
    if account["provider"] == "local":
        return LocalFolderProvider(account["local_path"], account["quota_total"])
    if account["provider"] == "google_drive":
        from backend.providers.google_drive import auth as g_auth
        from backend.providers.google_drive.adapter import GoogleDriveProvider
        creds = g_auth.credentials_from_json(account["token_json"])
        if g_auth.refresh_if_needed(creds):  # expired access token -> refresh and persist
            meta.update_account(account["id"], token_json=g_auth.credentials_to_json(creds))
        provider = GoogleDriveProvider(creds, account.get("remote_folder"))
        if not account.get("remote_folder"):
            meta.update_account(account["id"], remote_folder=provider.ensure_folder())
        return provider
    raise AccountError(f"unknown provider {account['provider']}")


def refresh_quota(account_id: int) -> dict:
    account = meta.get_account(account_id)
    try:
        quota = get_provider(account).get_quota()
    except Exception as exc:
        record_failure(account_id, str(exc))
        raise
    meta.update_account(account_id, quota_total=quota.total, quota_used=quota.used)
    return meta.get_account(account_id)


def usable_accounts(user_id: int, refresh: bool = False) -> list:
    """Active accounts, optionally with a fresh quota reading. Accounts that fail the check are skipped."""
    out = []
    for acc in meta.list_accounts(user_id):
        if acc["status"] != "active":
            continue
        if refresh:
            try:
                acc = refresh_quota(acc["id"])
            except Exception as exc:
                log.warning("account %s skipped: %s", acc["email"], exc)
                continue
        out.append(acc)
    return out


def record_failure(account_id: int, error: str) -> None:
    meta.record_account_failure(account_id, error, config.ACCOUNT_FAILURE_THRESHOLD)


def record_success(account_id: int, had_failures: bool = False) -> None:
    if had_failures:
        meta.reset_account_health(account_id)


def reactivate(account_id: int) -> dict:
    """Re-check an account (after an error) and mark it healthy again if it responds."""
    meta.reset_account_health(account_id)
    return refresh_quota(account_id)


def disconnect(account_id: int, user_id: int, force: bool = False) -> None:
    if not meta.get_account(account_id, user_id):
        raise AccountError("account not found")
    chunks = meta.account_chunk_count(account_id)
    if chunks and not force:
        raise AccountInUseError(chunks)
    if chunks:
        meta.delete_locations_for_account(account_id)
    meta.delete_account(account_id)
