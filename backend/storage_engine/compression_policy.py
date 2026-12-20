"""Decide whether compressing a file is worth the CPU time."""
ALREADY_COMPRESSED_EXT = {
    "jpg", "jpeg", "png", "gif", "webp", "heic", "avif", "mp4", "mkv", "webm", "mov", "avi", "m4v", "mp3",
    "aac", "m4a", "ogg", "opus", "flac", "zip", "gz", "tgz", "bz2", "xz", "zst", "7z", "rar", "docx", "xlsx",
    "pptx", "jar", "apk",
}
MIN_SIZE = 512
MIN_SAVING = 0.05  # keep a compressed chunk only if it is at least 5% smaller


def should_compress(mime: str, ext: str, size: int) -> bool:
    if size < MIN_SIZE or (ext or "").lower() in ALREADY_COMPRESSED_EXT:
        return False
    mime = mime or ""
    if mime.startswith(("video/", "image/")) and mime not in ("image/svg+xml", "image/bmp", "image/tiff"):
        return False
    return True


def worth_keeping(original_size: int, compressed_size: int) -> bool:
    return compressed_size <= original_size * (1 - MIN_SAVING)
