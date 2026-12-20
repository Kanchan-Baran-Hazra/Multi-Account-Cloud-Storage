"""Coordinates an upload: read chunk -> compress -> encrypt -> pick account -> upload -> record location."""
import logging
import os
from dataclasses import dataclass

from backend import config
from backend.database import metadata_manager as meta
from backend.storage_engine import chunk_engine, compression_engine, compression_policy, encryption_engine
from backend.storage_engine.integrity_manager import sha256_bytes
from backend.storage_manager import account_manager
from backend.storage_manager.placement_engine import NoCapacityError, PlacementEngine
from backend.storage_manager.retry_manager import retry

log = logging.getLogger(__name__)


class UploadError(Exception):
    pass


class NoAccountsError(UploadError):
    pass


class InsufficientStorageError(UploadError):
    pass


class UploadCancelled(Exception):
    pass


@dataclass
class PreparedChunk:
    stored: bytes
    sha256: str
    stored_sha256: str
    compressed: bool
    encrypted: bool


def prepare_chunk(data: bytes, use_compression: bool) -> PreparedChunk:
    stored, compressed = data, False
    if use_compression:
        candidate = compression_engine.compress(data)
        if compression_policy.worth_keeping(len(data), len(candidate)):
            stored, compressed = candidate, True
    encrypted = encryption_engine.enabled()
    if encrypted:
        stored = encryption_engine.encrypt(stored)
    return PreparedChunk(stored, sha256_bytes(data), sha256_bytes(stored), compressed, encrypted)


def _place_chunk(file_id, chunk, prep, engine, providers, replicas) -> int:
    """Upload one chunk to `replicas` different accounts, failing over to others on errors."""
    name = f"f{file_id}_c{chunk.index:06d}.chunk"
    chunk_id = meta.add_chunk(file_id, chunk.index, chunk.offset, chunk.size, len(prep.stored),
                              prep.compressed, prep.encrypted, prep.sha256, prep.stored_sha256)
    used_accounts, placed = set(), 0
    while placed < replicas:
        try:
            account = engine.select(len(prep.stored), exclude=used_accounts)
        except NoCapacityError:
            break
        aid = account["id"]
        try:
            provider = providers.get(aid) or providers.setdefault(aid, account_manager.get_provider(account))
            remote_id = retry(lambda: provider.upload_chunk(name, prep.stored), what=f"upload {name}")
        except Exception as exc:
            log.warning("account %s failed for %s: %s", account["email"], name, exc)
            account_manager.record_failure(aid, str(exc))
            engine.exclude(aid)  # fail over to another account
            continue
        meta.add_location(chunk_id, aid, remote_id)
        meta.add_account_usage(aid, len(prep.stored))
        engine.consume(aid, len(prep.stored))
        used_accounts.add(aid)
        placed += 1
    if placed == 0:
        raise UploadError(f"no account could store chunk {chunk.index} (all full or unreachable)")
    return placed


def _cancelled(file_id: int) -> bool:
    f = meta.get_file(file_id)
    return f is None or f["status"] == "deleting"


def upload_file(file_id: int, user_id: int, temp_path: str) -> None:
    """Runs in a worker thread. Safe to call again for a failed/interrupted upload: finished chunks are skipped."""
    from backend.storage_manager import cleanup
    file = meta.get_file(file_id)
    if not file:
        return
    session_id = None
    try:
        accounts = account_manager.usable_accounts(user_id, refresh=True)
        if not accounts:
            raise NoAccountsError("no healthy storage account is connected")
        engine = PlacementEngine(accounts)
        replicas = config.REPLICATION_FACTOR
        use_comp = compression_policy.should_compress(file["mime"], file["ext"], file["size"])

        chunk_size = file["chunk_size"]
        total = chunk_engine.count_chunks(file["size"], chunk_size)
        meta.delete_incomplete_chunks(file_id)
        done = meta.completed_chunk_indices(file_id)
        remaining = file["size"] - sum(min(chunk_size, file["size"] - i * chunk_size) for i in done)
        if not use_comp and remaining * replicas > engine.total_free():
            raise InsufficientStorageError(
                f"not enough free space across connected accounts for {remaining * replicas} bytes")

        session_id = meta.create_session(file_id, total)
        meta.update_file(file_id, status="uploading", error=None, chunk_count=total)
        done_count = len(done)
        providers = {}
        for idx in range(total):
            if idx in done:
                continue
            if _cancelled(file_id):
                raise UploadCancelled()
            chunk = chunk_engine.read_chunk(temp_path, idx, chunk_size)
            _place_chunk(file_id, chunk, prepare_chunk(chunk.data, use_comp), engine, providers, replicas)
            done_count += 1
            meta.update_file(file_id, progress=round(100 * done_count / total, 1))
            meta.update_session(session_id, done_count)

        meta.update_file(file_id, status="complete", progress=100, error=None, temp_path=None)
        meta.update_session(session_id, done_count, "complete")
        _remove(temp_path)
    except UploadCancelled:
        cleanup.finish_delete(file_id)
    except Exception as exc:
        log.exception("upload of file %s failed", file_id)
        meta.update_file(file_id, status="failed", error=str(exc)[:500])
        if session_id:
            meta.update_session(session_id, 0, "failed", str(exc)[:500])
        # chunks already stored and the temp file are kept so the upload can be resumed


def _remove(path) -> None:
    try:
        if path:
            os.remove(path)
    except FileNotFoundError:
        pass
