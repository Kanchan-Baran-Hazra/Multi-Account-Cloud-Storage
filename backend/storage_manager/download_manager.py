"""Fetch chunks from whichever account holds them, verify, decrypt, decompress."""
import logging
import threading
from collections import OrderedDict

from backend import config
from backend.database import metadata_manager as meta
from backend.models.chunk import Chunk
from backend.storage_engine import decompression_engine, encryption_engine
from backend.storage_engine.integrity_manager import IntegrityError, verify_bytes
from backend.storage_manager import account_manager
from backend.storage_manager.retry_manager import retry

log = logging.getLogger(__name__)


class ChunkUnavailableError(Exception):
    pass


class _LRU:
    def __init__(self):
        self._d, self._size, self._lock = OrderedDict(), 0, threading.Lock()

    def get(self, key):
        with self._lock:
            if key in self._d:
                self._d.move_to_end(key)
                return self._d[key]

    def put(self, key, value: bytes):
        if len(value) > config.CACHE_BYTES:
            return
        with self._lock:
            if key in self._d:
                self._size -= len(self._d.pop(key))
            self._d[key] = value
            self._size += len(value)
            while self._size > config.CACHE_BYTES:
                _, old = self._d.popitem(last=False)
                self._size -= len(old)

    def clear(self):
        with self._lock:
            self._d.clear()
            self._size = 0


cache = _LRU()  # keeps recently used chunks so video seeking does not re-download them


def _giveup(exc: Exception) -> bool:
    return isinstance(exc, (FileNotFoundError, ValueError))


def get_stored_chunk(chunk: Chunk) -> bytes:
    """Raw stored bytes (verified). Tries every location, healthiest account first."""
    locations = meta.get_locations(chunk.id)
    locations.sort(key=lambda l: (l["account_status"] != "active", l["fail_count"]))
    errors = []
    for loc in locations:
        account = meta.get_account(loc["account_id"])
        try:
            provider = account_manager.get_provider(account)
            data = retry(lambda: provider.download_chunk(loc["remote_id"]), giveup=_giveup, what="download chunk")
            verify_bytes(data, chunk.stored_sha256, f"chunk {chunk.idx}")
            return data
        except (IntegrityError, FileNotFoundError) as exc:  # this copy is bad; the account itself is fine
            meta.mark_location(loc["location_id"], "missing")
            errors.append(f"{account['email']}: {exc}")
        except Exception as exc:
            account_manager.record_failure(account["id"], str(exc))
            errors.append(f"{account['email']}: {exc}")
    raise ChunkUnavailableError(f"chunk {chunk.idx} of file {chunk.file_id} unavailable ({'; '.join(errors) or 'no locations'})")


def get_original_chunk(chunk: Chunk) -> bytes:
    cached = cache.get(chunk.id)
    if cached is not None:
        return cached
    data = get_stored_chunk(chunk)
    if chunk.encrypted:
        data = encryption_engine.decrypt(data)
    if chunk.compressed:
        data = decompression_engine.decompress(data)
    verify_bytes(data, chunk.sha256, f"chunk {chunk.idx}")
    cache.put(chunk.id, data)
    return data
