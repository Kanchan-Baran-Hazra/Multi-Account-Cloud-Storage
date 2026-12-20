"""Serve arbitrary byte ranges by fetching only the chunks that overlap the range."""
from bisect import bisect_right
from typing import Iterator, List, Tuple

from backend.database import metadata_manager as meta
from backend.models.chunk import Chunk
from backend.storage_manager import download_manager


def map_range(chunks: List[Chunk], start: int, end: int) -> List[Tuple[Chunk, int, int]]:
    """Map the inclusive original byte range [start, end] to (chunk, slice_from, slice_to_exclusive)."""
    if not chunks or end < start:
        return []
    offsets = [c.original_offset for c in chunks]
    i = max(0, bisect_right(offsets, start) - 1)
    out = []
    while i < len(chunks) and chunks[i].original_offset <= end:
        c = chunks[i]
        lo = max(start, c.original_offset) - c.original_offset
        hi = min(end + 1, c.original_end) - c.original_offset
        if hi > lo:
            out.append((c, lo, hi))
        i += 1
    return out


def iter_range(file_id: int, start: int, end: int) -> Iterator[bytes]:
    chunks = [Chunk.from_row(r) for r in meta.get_chunks(file_id)]
    for chunk, lo, hi in map_range(chunks, start, end):
        data = download_manager.get_original_chunk(chunk)
        yield data[lo:hi] if (lo or hi != len(data)) else data


def iter_file(file_id: int) -> Iterator[bytes]:
    for row in meta.get_chunks(file_id):
        yield download_manager.get_original_chunk(Chunk.from_row(row))
