"""File listing, folders, rename/move."""
import posixpath
from typing import Optional

from backend.database import metadata_manager as meta
from backend.models.file import FileRecord


class FileServiceError(Exception):
    pass


def normalize_folder(path: Optional[str]) -> str:
    path = (path or "/").replace("\\", "/").strip()
    if ".." in path.split("/"):
        raise FileServiceError("folder path cannot contain '..'")
    path = posixpath.normpath("/" + path.strip("/"))
    return "/" if path in ("", ".", "//") else path


def clean_name(name: str) -> str:
    name = (name or "").replace("\\", "/").split("/")[-1].strip()
    if not name or name in (".", ".."):
        raise FileServiceError("file name cannot be empty")
    return name[:255]


def public(row: dict) -> dict:
    return FileRecord.from_row(row).public()


def get_file(user_id: int, file_id: int) -> dict:
    row = meta.get_file(file_id, user_id)
    if not row:
        raise FileServiceError("file not found")
    return row


def subfolders(user_id: int, parent: str) -> list:
    prefix = "/" if parent == "/" else parent + "/"
    names = set()
    for p in meta.list_folder_paths(user_id):
        if p != parent and p.startswith(prefix):
            names.add(p[len(prefix):].split("/")[0])
    return sorted(names, key=str.lower)


def list_directory(user_id: int, folder: str = "/", q: Optional[str] = None, sort: str = "created_at",
                   order: str = "desc") -> dict:
    folder = normalize_folder(folder)
    files = [public(r) for r in meta.list_files(user_id, folder, q, sort, order)]
    return {"folder": folder, "folders": [] if q else subfolders(user_id, folder), "files": files, "search": q or None}


def create_folder(user_id: int, path: str) -> str:
    path = normalize_folder(path)
    if path == "/":
        raise FileServiceError("choose a folder name")
    meta.create_folder(user_id, path)
    return path


def update_file(user_id: int, file_id: int, name: Optional[str] = None, folder: Optional[str] = None) -> dict:
    get_file(user_id, file_id)
    fields = {}
    if name is not None:
        fields["name"] = clean_name(name)
    if folder is not None:
        fields["folder"] = normalize_folder(folder)
    meta.update_file(file_id, **fields)
    return public(meta.get_file(file_id))
