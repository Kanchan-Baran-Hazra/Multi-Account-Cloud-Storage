"""Rebuild an original file from its chunks (already decompressed/decrypted)."""
import hashlib
from typing import Iterable, Optional

from backend.storage_engine.integrity_manager import IntegrityError


def reconstruct_file(chunks: Iterable[bytes], out_path, expected_sha256: Optional[str] = None,
                     expected_size: Optional[int] = None) -> int:
    """Write chunks in order to out_path and verify size/checksum. Returns bytes written."""
    h, total = hashlib.sha256(), 0
    with open(out_path, "wb") as out:
        for data in chunks:
            out.write(data)
            h.update(data)
            total += len(data)
    if expected_size is not None and total != expected_size:
        raise IntegrityError(f"size mismatch: expected {expected_size}, got {total}")
    if expected_sha256 and h.hexdigest() != expected_sha256:
        raise IntegrityError("whole-file checksum mismatch")
    return total
