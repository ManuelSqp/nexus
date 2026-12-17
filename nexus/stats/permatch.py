"""Results worked out from one cached match, kept in memory (5.128).

Pages like Deaths or Clutches & post-plants go through your last 80 to 120 matches on every visit, and almost all of
that time went to reading and parsing the match files (about 340 KB each). Each page's result for one match is
small, so it's kept here, keyed by the file's size and change time: a match that changes is worked out again, and
the oldest results go once there are MAX of them.
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from pathlib import Path

MAX = 20000
_memo: OrderedDict = OrderedDict()
_lock = threading.Lock()


def cached(kind: str, f: Path, extra, compute):
    """compute() -> (value, keep): the value for this match file, worked out once while the file stays the same.
    keep=False: don't keep it (e.g. made without the map's callouts, which may load later)."""
    try:
        st = Path(f).stat()
    except OSError:
        return compute()[0]
    key = (kind, str(f), st.st_mtime_ns, st.st_size, extra)
    with _lock:
        if key in _memo:
            _memo.move_to_end(key)
            return _memo[key]
    value, keep = compute()
    if keep:
        with _lock:
            _memo[key] = value
            while len(_memo) > MAX:
                _memo.popitem(last=False)
    return value


def clear() -> None:
    with _lock:
        _memo.clear()
