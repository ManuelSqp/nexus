"""The Riot ID check when adding or editing a player (5.24.1).

Before, a typo or an account that hadn't played lately only showed up later, as an error on the player's page. Now
the form asks HenrikDev right away (while you type, and again when you save):

- found: the name and tag as Riot writes them, and the region the account plays in (the form switches to it);
- unknown: Riot doesn't know this Riot ID: saving is refused (a "Save anyway" box for a brand-new account);
- no region: the account exists but hasn't played lately: saved, with a note to play a match first;
- no key / HenrikDev busy or down: no check, saving works as before.

Answers are kept 10 minutes; each account can check 30 Riot IDs per 10 minutes (the server's API key is shared)."""
from __future__ import annotations

import threading
import time
from collections import deque
from pathlib import Path

from flask import g, jsonify, request

from .. import henrik

TTL_S = 600
LIMIT, WINDOW_S = 30, 600
_cache: dict[tuple[str, str], tuple[float, dict]] = {}
_asks: dict[int, deque] = {}
_lock = threading.Lock()


def _client(store) -> henrik.HenrikClient:
    c = henrik.HenrikClient(store.get("henrik_api_key"), Path(store.data_dir) / "cache",
                            store.get("henrik_base_url") or "https://api.henrikdev.xyz", max_retries=0)
    c.timeout = 8
    return c


def check(store, name: str, tag: str) -> dict:
    """-> {"state": found | unknown | no_region | offline | nokey, "msg", "name", "tag", "region", "level"}."""
    name, tag = (name or "").strip(), (tag or "").strip().lstrip("#")
    if not name or not tag:
        return {"state": "empty", "msg": ""}
    if not store.get("henrik_api_key"):
        return {"state": "nokey", "msg": ""}
    key = (name.lower(), tag.lower())
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < TTL_S:
            return dict(hit[1])
    try:
        d = henrik.account(_client(store), name, tag)
    except henrik.HenrikError as e:
        if e.code == 22 or (e.status == 404 and e.code in (None, 0)):
            out = {"state": "unknown", "msg": henrik.UNKNOWN_ID}
        elif e.code == 23:
            out = {"state": "no_region", "msg": henrik.NO_REGION}
        else:                                           # no key, busy, down: don't stand in the way
            return {"state": "offline", "msg": ""}
    else:
        region = str(d.get("region") or "").lower()
        out = {"state": "found" if region else "no_region", "msg": "" if region else henrik.NO_REGION,
               "name": d.get("name") or name, "tag": d.get("tag") or tag, "region": region,
               "level": d.get("account_level")}
    with _lock:
        if len(_cache) > 2000:
            _cache.clear()
        _cache[key] = (time.time(), out)
    return dict(out)


def allowed(uid: int) -> bool:
    now = time.time()
    with _lock:
        q = _asks.setdefault(uid, deque())
        while q and now - q[0] > WINDOW_S:
            q.popleft()
        if len(q) >= LIMIT:
            return False
        q.append(now)
        return True


def register(app, store) -> None:
    @app.get("/profiles/check-riot-id")
    def riot_id_check():
        if not allowed(g.user.id):
            return jsonify(state="offline", msg="")
        return jsonify(check(store, request.args.get("name", ""), request.args.get("tag", "")))
