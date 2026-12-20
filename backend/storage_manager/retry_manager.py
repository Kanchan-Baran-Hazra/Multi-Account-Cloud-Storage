"""Retry flaky operations with exponential backoff and jitter."""
import logging
import random
import time
from typing import Callable, Optional, TypeVar

from backend import config

log = logging.getLogger(__name__)
T = TypeVar("T")


def retry(fn: Callable[[], T], attempts: Optional[int] = None, base_delay: Optional[float] = None,
          giveup: Optional[Callable[[Exception], bool]] = None, what: str = "operation") -> T:
    attempts = attempts or config.RETRY_ATTEMPTS
    base = config.RETRY_BASE_DELAY if base_delay is None else base_delay
    for n in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:
            if n == attempts or (giveup and giveup(exc)):
                raise
            delay = base * (2 ** (n - 1)) * (0.5 + random.random())
            log.warning("%s failed (attempt %d/%d): %s - retrying in %.1fs", what, n, attempts, exc, delay)
            time.sleep(delay)
