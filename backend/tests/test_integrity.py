import pytest

from backend.storage_engine import encryption_engine
from backend.storage_engine.integrity_manager import IntegrityError, sha256_bytes, sha256_file, verify_bytes
from backend.storage_engine.reconstruction_engine import reconstruct_file
from backend import config


def test_sha256(tmp_path):
    p = tmp_path / "f"
    p.write_bytes(b"abc")
    assert sha256_file(p) == sha256_bytes(b"abc")
    verify_bytes(b"abc", sha256_bytes(b"abc"))
    with pytest.raises(IntegrityError):
        verify_bytes(b"abd", sha256_bytes(b"abc"))


def test_reconstruct_detects_corruption(tmp_path):
    with pytest.raises(IntegrityError):
        reconstruct_file([b"abc"], tmp_path / "o", expected_sha256=sha256_bytes(b"xyz"))


def test_encryption_roundtrip(monkeypatch):
    import base64, os
    monkeypatch.setattr(config, "ENCRYPTION_KEY", base64.b64encode(os.urandom(32)).decode())
    blob = encryption_engine.encrypt(b"secret data")
    assert b"secret" not in blob and encryption_engine.decrypt(blob) == b"secret data"
