"""5.149.0: short votes in the team: one question, two to six answers, over in a few days.

Everyone in the team votes once (and can change it while it's open); who voted for what is visible unless the poll is
secret. Closed when its time is up or everyone has voted. Stored in data/teams/<tid>/polls.json."""
from __future__ import annotations

import secrets
import time

MAX_OPEN = 8
KEEP = 60
OPTIONS = (2, 6)
DAYS = (1, 2, 3, 7)


def make(uid: int, by: str, question: str, options: list[str], days: int = 3, secret: bool = False, now: float | None = None) -> dict | None:
    """A new poll, or None when the question or the answers don't work."""
    q = " ".join(str(question or "").split())[:140]
    opts = list(dict.fromkeys(o for o in (" ".join(str(x or "").split())[:60] for x in options) if o))[:OPTIONS[1]]
    if not q or len(opts) < OPTIONS[0]:
        return None
    t = now or time.time()
    return {"id": secrets.token_hex(4), "uid": uid, "by": by, "q": q, "options": opts, "at": t,
            "until": t + 86400 * (days if days in DAYS else 3), "secret": bool(secret), "votes": {}, "closed": False}


def is_open(p: dict, now: float | None = None) -> bool:
    return not p.get("closed") and (now or time.time()) < p["until"]


def vote(p: dict, uid: int, i: int, voters: int = 0, now: float | None = None) -> bool:
    """One vote (the same answer again takes it back). voters: how many can vote; all of them: closed."""
    if not is_open(p, now) or not 0 <= i < len(p["options"]):
        return False
    if p["votes"].get(str(uid)) == i:
        p["votes"].pop(str(uid))
    else:
        p["votes"][str(uid)] = i
    if voters and len(p["votes"]) >= voters:
        p["closed"] = True
    return True


def view(p: dict, uid: int, names: dict[int, str], now: float | None = None) -> dict:
    """For the page: per answer the votes and names, the winner(s), whether you voted."""
    n = len(p["votes"])
    rows = []
    for i, o in enumerate(p["options"]):
        who = [names.get(int(u), "?") for u, v in p["votes"].items() if v == i]
        rows.append({"i": i, "text": o, "n": len(who), "share": len(who) / n if n else 0, "who": [] if p["secret"] else sorted(who)})
    top = max((r["n"] for r in rows), default=0)
    open_ = is_open(p, now)
    return {**{k: p[k] for k in ("id", "uid", "by", "q", "at", "until", "secret")}, "rows": rows, "n": n, "open": open_, "mine": p["votes"].get(str(uid)),
            "won": [r["text"] for r in rows if r["n"] == top and top] if not open_ else [],
            "hours": max(0, round((p["until"] - (now or time.time())) / 3600))}
