import os

import pytest

from backend import config
from backend.database import metadata_manager as meta
from backend.services import storage_service
from backend.storage_manager import account_manager, download_manager, upload_manager
from backend.storage_manager.placement_engine import NoCapacityError, PlacementEngine


def make_file(tmp_path, size=1_200_000, text=False, name="data.bin"):
    p = tmp_path / name
    p.write_bytes((b"lorem ipsum dolor " * (size // 18 + 1))[:size] if text else os.urandom(size))
    return p


def store(user_id, tmp_path, p, name=None):
    """Register + upload synchronously (same code path the background worker runs)."""
    from backend.storage_engine import file_analyzer
    from backend.storage_engine.integrity_manager import sha256_file
    import shutil
    work = tmp_path / ("upload_" + p.name)          # a successful upload deletes its temp file, so give it a copy
    shutil.copy(p, work)
    info = file_analyzer.analyze_file(work, name or p.name)
    fid = meta.create_file(user_id, info.name, info.mime, info.ext, info.size, sha256_file(work), config.CHUNK_SIZE, "/", str(work))
    upload_manager.upload_file(fid, user_id, str(work))
    return fid


def test_distributes_across_accounts_and_restores(user_id, tmp_path):
    for n in "abc":
        account_manager.register_local_account(user_id, n, 50)
    p = make_file(tmp_path)
    fid = store(user_id, tmp_path, p)
    f = meta.get_file(fid)
    assert f["status"] == "complete" and f["chunk_count"] == 5
    used = {l["account_id"] for c in meta.get_chunks(fid) for l in meta.get_locations(c["id"])}
    assert len(used) == 3                                        # chunks spread over all accounts
    out = tmp_path / "restored.bin"
    storage_service.restore_to_path(fid, out)
    assert out.read_bytes() == p.read_bytes()


def test_compressible_file_is_smaller_on_storage(user_id, tmp_path):
    account_manager.register_local_account(user_id, "a", 50)
    fid = store(user_id, tmp_path, make_file(tmp_path, text=True, name="t.txt"))
    f = meta.get_file(fid)
    assert f["stored_bytes"] < f["size"] / 5


def test_failover_when_an_account_breaks(user_id, tmp_path, monkeypatch):
    good = account_manager.register_local_account(user_id, "good", 50)
    bad = account_manager.register_local_account(user_id, "bad", 500)  # biggest -> chosen first
    real = account_manager.get_provider

    def flaky(acc):
        if acc["id"] == bad:
            raise ConnectionError("account offline")
        return real(acc)

    monkeypatch.setattr(account_manager, "get_provider", flaky)
    fid = store(user_id, tmp_path, make_file(tmp_path, 600_000))
    assert meta.get_file(fid)["status"] == "complete"
    assert {l["account_id"] for c in meta.get_chunks(fid) for l in meta.get_locations(c["id"])} == {good}
    assert meta.get_account(bad)["fail_count"] >= 1


def test_no_accounts_fails_cleanly(user_id, tmp_path):
    fid = store(user_id, tmp_path, make_file(tmp_path, 1000))
    f = meta.get_file(fid)
    assert f["status"] == "failed" and "no healthy" in f["error"]


def test_insufficient_space(user_id, tmp_path):
    account_manager.register_local_account(user_id, "tiny", 1)
    fid = store(user_id, tmp_path, make_file(tmp_path, 3_000_000))
    assert meta.get_file(fid)["status"] == "failed"


def test_resume_skips_finished_chunks(user_id, tmp_path, monkeypatch):
    account_manager.register_local_account(user_id, "a", 50)
    p = make_file(tmp_path)
    calls = {"n": 0}
    real = upload_manager._place_chunk

    def dying(*a, **kw):
        calls["n"] += 1
        if calls["n"] == 3:
            raise RuntimeError("power cut")
        return real(*a, **kw)

    monkeypatch.setattr(upload_manager, "_place_chunk", dying)
    fid = store(user_id, tmp_path, p)
    assert meta.get_file(fid)["status"] == "failed" and len(meta.completed_chunk_indices(fid)) == 2
    monkeypatch.setattr(upload_manager, "_place_chunk", real)
    upload_manager.upload_file(fid, user_id, str(tmp_path / ('upload_' + p.name)))   # resume
    assert meta.get_file(fid)["status"] == "complete"
    out = tmp_path / "o.bin"
    storage_service.restore_to_path(fid, out)
    assert out.read_bytes() == p.read_bytes()


def test_replication_survives_losing_a_copy(user_id, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPLICATION_FACTOR", 2)
    a = account_manager.register_local_account(user_id, "a", 50)
    account_manager.register_local_account(user_id, "b", 50)
    p = make_file(tmp_path, 500_000)
    fid = store(user_id, tmp_path, p)
    assert all(len(meta.get_locations(c["id"])) == 2 for c in meta.get_chunks(fid))
    for f in (config.LOCAL_ACCOUNTS_DIR / f"user{user_id}_a").glob("*.chunk"):   # wipe account a
        f.unlink()
    out = tmp_path / "o.bin"
    storage_service.restore_to_path(fid, out)
    assert out.read_bytes() == p.read_bytes()


def test_corrupted_chunk_is_detected(user_id, tmp_path):
    account_manager.register_local_account(user_id, "a", 50)
    fid = store(user_id, tmp_path, make_file(tmp_path, 100_000))
    for f in (config.LOCAL_ACCOUNTS_DIR / f"user{user_id}_a").glob("*.chunk"):
        f.write_bytes(b"corrupt" * 100)
    with pytest.raises(download_manager.ChunkUnavailableError):
        storage_service.restore_to_path(fid, tmp_path / "o.bin")


def test_delete_removes_remote_chunks(user_id, tmp_path):
    account_manager.register_local_account(user_id, "a", 50)
    fid = store(user_id, tmp_path, make_file(tmp_path, 500_000))
    d = config.LOCAL_ACCOUNTS_DIR / f"user{user_id}_a"
    assert list(d.glob("*.chunk"))
    assert storage_service.delete_file(user_id, fid) == 0
    assert not list(d.glob("*.chunk")) and meta.get_file(fid) is None


def test_placement_prefers_most_free_and_respects_size():
    accs = [{"id": 1, "quota_total": 100, "quota_used": 90}, {"id": 2, "quota_total": 100, "quota_used": 10}]
    e = PlacementEngine(accs, reserve=0)
    assert e.select(5)["id"] == 2
    assert e.select(5, exclude=[2])["id"] == 1
    with pytest.raises(NoCapacityError):
        e.select(95)


def test_disconnect_protects_stored_data(user_id, tmp_path):
    aid = account_manager.register_local_account(user_id, "a", 50)
    store(user_id, tmp_path, make_file(tmp_path, 10_000))
    with pytest.raises(account_manager.AccountInUseError):
        account_manager.disconnect(aid, user_id)
    account_manager.disconnect(aid, user_id, force=True)
    assert meta.get_account(aid) is None
