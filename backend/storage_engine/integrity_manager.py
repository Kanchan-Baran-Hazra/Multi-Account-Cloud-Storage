"""SHA-256 helpers."""
import hashlib


class IntegrityError(Exception):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path, block: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(block)
            if not b:
                return h.hexdigest()
            h.update(b)


def verify_bytes(data: bytes, expected: str, what: str = "data") -> None:
    actual = sha256_bytes(data)
    if actual != expected:
        raise IntegrityError(f"checksum mismatch for {what}")


def verify_file(path, expected: str) -> bool:
    return sha256_file(path) == expected
