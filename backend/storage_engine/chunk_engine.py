"""Split files into fixed-size chunks (the last one may be smaller)."""
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List


@dataclass
class Chunk:
    index: int
    offset: int
    data: bytes

    @property
    def size(self) -> int:
        return len(self.data)


def count_chunks(size: int, chunk_size: int) -> int:
    return -(-size // chunk_size)


def read_chunk(path, index: int, chunk_size: int) -> Chunk:
    with open(path, "rb") as f:
        f.seek(index * chunk_size)
        return Chunk(index, index * chunk_size, f.read(chunk_size))


def iter_chunks(path, chunk_size: int) -> Iterator[Chunk]:
    """Yield one chunk at a time so memory stays at one chunk."""
    with open(path, "rb") as f:
        index = 0
        while True:
            data = f.read(chunk_size)
            if not data:
                return
            yield Chunk(index, index * chunk_size, data)
            index += 1


def split_file(path, out_dir, chunk_size: int) -> List[Path]:
    """Write chunks to disk as <name>.part0000, .part0001 ... and return their paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for ch in iter_chunks(path, chunk_size):
        p = out_dir / f"{Path(path).name}.part{ch.index:04d}"
        p.write_bytes(ch.data)
        paths.append(p)
    return paths
