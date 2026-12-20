import os

from backend.storage_engine import compression_engine, compression_policy, decompression_engine, file_analyzer
from backend.storage_manager.upload_manager import prepare_chunk


def test_roundtrip_and_ratio():
    data = b"hello world " * 5000
    packed = compression_engine.compress(data)
    assert len(packed) < len(data) / 5
    assert decompression_engine.decompress(packed) == data


def test_policy():
    assert compression_policy.should_compress("text/plain", "txt", 10_000)
    assert not compression_policy.should_compress("video/mp4", "mp4", 10**8)
    assert not compression_policy.should_compress("application/zip", "zip", 10**6)
    assert not compression_policy.should_compress("text/plain", "txt", 100)


def test_incompressible_chunk_is_stored_raw():
    prep = prepare_chunk(os.urandom(50_000), True)
    assert prep.compressed is False and len(prep.stored) == 50_000


def test_analyzer(tmp_path):
    p = tmp_path / "x.bin"
    p.write_bytes(b"%PDF-1.4 rest")
    info = file_analyzer.analyze_file(p, "report.pdf")
    assert (info.mime, info.ext, info.size) == ("application/pdf", "pdf", 13)
    assert file_analyzer.analyze_file(p, "noext").mime == "application/pdf"  # sniffed
