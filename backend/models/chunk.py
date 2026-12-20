from dataclasses import dataclass, fields


@dataclass
class Chunk:
    id: int
    file_id: int
    idx: int
    original_offset: int
    original_size: int
    stored_size: int
    compressed: bool
    encrypted: bool
    sha256: str
    stored_sha256: str

    @classmethod
    def from_row(cls, row: dict) -> "Chunk":
        names = {f.name for f in fields(cls)}
        d = {k: v for k, v in row.items() if k in names}
        d["compressed"], d["encrypted"] = bool(d["compressed"]), bool(d["encrypted"])
        return cls(**d)

    @property
    def original_end(self) -> int:
        return self.original_offset + self.original_size  # exclusive
