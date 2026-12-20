"""Delete a file's chunks from every account, then its database rows."""
import logging
import os

from backend.database import metadata_manager as meta
from backend.storage_manager import account_manager
from backend.storage_manager.retry_manager import retry

log = logging.getLogger(__name__)


def delete_remote_chunks(file_id: int) -> int:
    """Best effort: returns how many remote chunks could not be deleted."""
    failures, providers = 0, {}
    for loc in meta.get_file_locations(file_id):
        try:
            account = meta.get_account(loc["account_id"])
            provider = providers.get(account["id"]) or providers.setdefault(account["id"], account_manager.get_provider(account))
            retry(lambda: provider.delete_chunk(loc["remote_id"]), what="delete chunk")
            meta.add_account_usage(account["id"], -loc["stored_size"])
        except Exception as exc:
            failures += 1
            log.warning("could not delete remote chunk %s: %s", loc["remote_id"], exc)
    return failures


def finish_delete(file_id: int) -> int:
    file = meta.get_file(file_id)
    failures = delete_remote_chunks(file_id)
    if file and file.get("temp_path"):
        try:
            os.remove(file["temp_path"])
        except FileNotFoundError:
            pass
    meta.delete_file(file_id)
    return failures
