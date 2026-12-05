"""5.36: share one of your aim routines with a code (Practice › Aim): *Share* on a routine of yours gives it a code like
ABCD-EFGH; a friend types it under *A routine from a friend* and gets a copy in their own routines. Sharing again brings
the code's copy up to date; *Stop sharing* ends it (copies already made stay). The same codes as the spots
(myspots.py: Crockford's base 32, 8 characters). Stored in data/aim/routinecodes.json."""
from __future__ import annotations

import secrets
import time
from pathlib import Path

from .. import docstore
from .myspots import CODE_ABC, CODE_LEN, norm_code, show_code  # noqa: F401 (show_code: for the pages)

MAX_CODES = 5000
KEEP = ("name", "kind", "minutes", "focus", "steps", "url", "code")


def codes_path(data_dir: Path) -> Path:
    return Path(data_dir) / "aim" / "routinecodes.json"


def _codes(data_dir: Path) -> dict:
    d = docstore.read(codes_path(data_dir), {})
    return d if isinstance(d, dict) else {}


def codes_for(data_dir: Path, uid: int) -> dict[str, str]:
    """routine id -> code, for one account's shared routines."""
    return {r.get("rid"): c for c, r in _codes(data_dir).items() if r.get("uid") == uid}


def share(data_dir: Path, uid: int, by: str, routine: dict) -> str:
    xs = _codes(data_dir)
    rid = routine.get("id", "")
    code = next((c for c, r in xs.items() if r.get("uid") == uid and r.get("rid") == rid), "")
    while not code or (code in xs and (xs[code].get("uid"), xs[code].get("rid")) != (uid, rid)):
        code = "".join(secrets.choice(CODE_ABC) for _ in range(CODE_LEN))
    xs[code] = {"routine": {k: routine[k] for k in KEEP if k in routine}, "uid": int(uid), "rid": rid, "by": by,
                "at": int(time.time())}
    if len(xs) > MAX_CODES:
        for c in sorted(xs, key=lambda k: xs[k].get("at", 0))[:len(xs) - MAX_CODES]:
            del xs[c]
    docstore.write(codes_path(data_dir), xs)
    return code


def unshare(data_dir: Path, uid: int, rid: str | None = None) -> int:
    """Drops one routine's code (rid) or all of an account's. -> how many."""
    xs = _codes(data_dir)
    gone = [c for c, r in xs.items() if r.get("uid") == uid and (rid is None or r.get("rid") == rid)]
    for c in gone:
        del xs[c]
    if gone:
        docstore.write(codes_path(data_dir), xs)
    return len(gone)


def by_code(data_dir: Path, code: str) -> dict | None:
    c = norm_code(code)
    return _codes(data_dir).get(c) if c else None
