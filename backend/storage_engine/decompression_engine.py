import zstandard


def decompress(data: bytes) -> bytes:
    return zstandard.ZstdDecompressor().decompress(data)
