"""Zstandard compression, applied to each chunk independently so any chunk can be read on its own."""
import zstandard

from backend import config


def compress(data: bytes, level: int = None) -> bytes:
    return zstandard.ZstdCompressor(level=level or config.COMPRESSION_LEVEL).compress(data)
