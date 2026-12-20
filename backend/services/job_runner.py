"""Background execution so API requests return immediately. (Swap for Celery + Redis if you outgrow threads.)"""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from backend import config

log = logging.getLogger(__name__)
_executor = None
_running = set()
_lock = threading.Lock()


def submit_upload(file_id: int, fn, *args) -> None:
    global _executor
    with _lock:
        if file_id in _running:
            return
        _running.add(file_id)
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=config.UPLOAD_WORKERS, thread_name_prefix="job")
        executor = _executor

    def _job():
        try:
            fn(file_id, *args)
        except Exception:
            log.exception("job for file %s crashed", file_id)
        finally:
            with _lock:
                _running.discard(file_id)

    executor.submit(_job)


def is_running(file_id: int) -> bool:
    with _lock:
        return file_id in _running


def shutdown() -> None:
    global _executor
    with _lock:
        ex, _executor = _executor, None
    if ex:
        ex.shutdown(wait=False, cancel_futures=True)
