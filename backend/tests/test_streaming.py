import os

import pytest

from backend.api.routes.download import parse_range
from backend.database import metadata_manager as meta
from backend.models.chunk import Chunk
from backend.storage_engine import streaming_engine
from backend.storage_manager import account_manager
from backend.tests.test_upload import make_file, store


def test_map_range_touches_only_needed_chunks():
    chunks = [Chunk(i, 1, i, i * 100, 100, 50, False, False, "", "") for i in range(10)]
    m = streaming_engine.map_range(chunks, 450, 620)
    assert [(c.idx, lo, hi) for c, lo, hi in m] == [(4, 50, 100), (5, 0, 100), (6, 0, 21)]
    assert streaming_engine.map_range(chunks, 0, 0)[0][1:] == (0, 1)
    assert streaming_engine.map_range(chunks, 999, 5000)[0][0].idx == 9


@pytest.mark.parametrize("start,end", [(0, 0), (0, 99), (262_143, 262_144), (300_000, 700_000), (1_199_999, 1_199_999), (5, 1_199_999)])
def test_iter_range_matches_original(user_id, tmp_path, start, end):
    account_manager.register_local_account(user_id, "a", 50)
    account_manager.register_local_account(user_id, "b", 50)
    p = make_file(tmp_path)
    fid = store(user_id, tmp_path, p)
    got = b"".join(streaming_engine.iter_range(fid, start, end))
    assert got == p.read_bytes()[start:end + 1]


def test_only_needed_chunks_are_downloaded(user_id, tmp_path, monkeypatch):
    from backend.storage_manager import download_manager
    account_manager.register_local_account(user_id, "a", 50)
    fid = store(user_id, tmp_path, make_file(tmp_path))          # 5 chunks of 256 KiB
    calls = []
    real = download_manager.get_stored_chunk
    monkeypatch.setattr(download_manager, "get_stored_chunk", lambda c: (calls.append(c.idx), real(c))[1])
    b"".join(streaming_engine.iter_range(fid, 1_100_000, 1_100_100))   # "seek to the end"
    assert calls == [4]


def test_parse_range():
    assert parse_range(None, 100) is None
    assert parse_range("bytes=0-9", 100) == (0, 9)
    assert parse_range("bytes=90-", 100) == (90, 99)
    assert parse_range("bytes=-10", 100) == (90, 99)
    assert parse_range("bytes=50-5000", 100) == (50, 99)
    assert parse_range("bytes=0-1,5-9", 100) is None
    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        parse_range("bytes=100-200", 100)
