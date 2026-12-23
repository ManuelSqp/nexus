"""5.160.1: how many wrong passwords and codes are allowed.

An attempt counts before the password is checked and is taken back when it was right. Before, it was written down
afterwards, and each request kept its own copy of the list: hundreds of guesses sent at the same moment were all checked
and the lockout never came."""
from __future__ import annotations

import threading
import time

_lock = threading.Lock()
KEYS = 5000                    # tracked at most; expired ones go first


class Limit:
    def __init__(self, seconds: float):
        self.seconds, self.tries = seconds, {}

    def take(self, **most: tuple[str, int]) -> str:
        """name=(key, how many): counts this attempt for every key. "" when it may go on, else the name of the full one
        (then nothing is counted)."""
        now = time.time()
        with _lock:
            if len(self.tries) > KEYS:
                self.tries = {k: ts for k, ts in self.tries.items() if now - ts[-1] < self.seconds}
            for name, (key, n) in most.items():
                if len([t for t in self.tries.get(key, []) if now - t < self.seconds]) >= n:
                    return name
            for key, _n in most.values():
                self.tries[key] = [t for t in self.tries.get(key, []) if now - t < self.seconds] + [now]
        return ""

    def right(self, clear: str, *others: str) -> None:
        """The attempt was right: forget the wrong ones of `clear`, and only this one of the others."""
        with _lock:
            self.tries.pop(clear, None)
            for k in others:
                if self.tries.get(k):
                    self.tries[k].pop()
                if not self.tries.get(k):
                    self.tries.pop(k, None)

    def count(self, key: str) -> int:
        with _lock:
            return len([t for t in self.tries.get(key, []) if time.time() - t < self.seconds])


def own_password(store, limit: Limit, user, password: str) -> bool:
    """The password typed again by someone logged in (to change it, turn two-factor off, delete the account): ten tries."""
    key = f"own|{user.id}"
    if limit.take(own=(key, 10)):
        return False
    ok = store.verify_login(user.username, password) is not None
    if ok:
        limit.right(key)
    return ok
