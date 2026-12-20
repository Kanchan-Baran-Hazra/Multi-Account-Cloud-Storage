import os

from backend.storage_engine import chunk_engine
from backend.storage_engine.reconstruction_engine import reconstruct_file


def test_split_and_reconstruct(tmp_path):
    src = tmp_path / "a.bin"
    src.write_bytes(os.urandom(10_000))
    chunks = list(chunk_engine.iter_chunks(src, 4096))
    assert [c.size for c in chunks] == [4096, 4096, 1808]
    assert chunk_engine.count_chunks(10_000, 4096) == 3
    out = tmp_path / "b.bin"
    reconstruct_file((c.data for c in chunks), out, expected_size=10_000)
    assert out.read_bytes() == src.read_bytes()


def test_read_chunk_by_index(tmp_path):
    src = tmp_path / "a.bin"
    src.write_bytes(bytes(range(256)) * 20)
    c = chunk_engine.read_chunk(src, 1, 1000)
    assert c.offset == 1000 and c.data == src.read_bytes()[1000:2000]


def test_split_file_writes_parts(tmp_path):
    src = tmp_path / "a.bin"
    src.write_bytes(b"x" * 2500)
    assert len(chunk_engine.split_file(src, tmp_path / "parts", 1000)) == 3
