"""Pick which account stores each chunk: the healthy account with the most free space that still fits it."""
from typing import Iterable, List

from backend import config
from backend.models.account import free_bytes


class NoCapacityError(Exception):
    pass


class PlacementEngine:
    def __init__(self, accounts: List[dict], reserve: int = None):
        self.reserve = config.ACCOUNT_RESERVE_BYTES if reserve is None else reserve
        self.accounts = {a["id"]: a for a in accounts}
        self.free = {a["id"]: free_bytes(a) for a in accounts}
        self.excluded = set()

    def total_free(self) -> int:
        return sum(max(0, f - self.reserve) for aid, f in self.free.items() if aid not in self.excluded)

    def exclude(self, account_id: int) -> None:
        self.excluded.add(account_id)

    def consume(self, account_id: int, size: int) -> None:
        self.free[account_id] -= size

    def select(self, size: int, exclude: Iterable[int] = ()) -> dict:
        skip = set(exclude) | self.excluded
        eligible = [aid for aid, f in self.free.items() if aid not in skip and f - self.reserve >= size]
        if not eligible:
            raise NoCapacityError(f"no connected account has room for a {size}-byte chunk")
        best = max(eligible, key=lambda aid: self.free[aid])
        return self.accounts[best]
