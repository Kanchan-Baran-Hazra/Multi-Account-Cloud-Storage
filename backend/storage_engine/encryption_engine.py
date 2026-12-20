"""Optional AES-256-GCM encryption of stored chunks. Set ENCRYPTION_KEY to enable.

Generate a key:  python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"
If you lose the key, encrypted files cannot be recovered.
"""
import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from backend import config


def enabled() -> bool:
    return bool(config.ENCRYPTION_KEY)


def _aes() -> AESGCM:
    key = base64.b64decode(config.ENCRYPTION_KEY)
    if len(key) != 32:
        raise ValueError("ENCRYPTION_KEY must be base64 of exactly 32 bytes")
    return AESGCM(key)


def encrypt(data: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + _aes().encrypt(nonce, data, None)


def decrypt(blob: bytes) -> bytes:
    return _aes().decrypt(blob[:12], blob[12:], None)
