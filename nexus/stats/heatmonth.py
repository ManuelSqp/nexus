"""5.71: where you die, this month against last month (Stats › a map › On the map). Deaths per game at each callout
in the last 30 days and the 30 before, and the callouts where it changed most. Plain data: game rows with
deaths_at [[side, callout], …] (stats/games.py)."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

DAYS = 30
MIN_GAMES = 3


def _when(r: dict) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(r.get("started_at") or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def split(rows: list[dict], map_name: str, now: datetime | None = None) -> tuple[list[dict], list[dict]]:
    now = now or datetime.now(timezone.utc)
    a, b = now - timedelta(days=DAYS), now - timedelta(days=2 * DAYS)
    this, last = [], []
    for r in rows:
        if r.get("map") != map_name or r.get("source") != "full":
            continue
        d = _when(r)
        if d is None:
            continue
        if d >= a:
            this.append(r)
        elif d >= b:
            last.append(r)
    return this, last


def per_game(rows: list[dict]) -> dict[tuple[str, str], float]:
    c: Counter = Counter()
    for r in rows:
        for x in r.get("deaths_at") or []:
            c[(x[0], x[1])] += 1
    n = len(rows) or 1
    return {k: v / n for k, v in c.items()}


def compare(rows: list[dict], map_name: str, now: datetime | None = None, limit: int = 6) -> dict | None:
    """{this_games, last_games, more: [{side, label, before, now}], less: [...]} or None (too few games)."""
    this, last = split(rows, map_name, now)
    if len(this) < MIN_GAMES or len(last) < MIN_GAMES:
        return None
    a, b = per_game(this), per_game(last)
    ch = []
    for k in set(a) | set(b):
        d = a.get(k, 0) - b.get(k, 0)
        if abs(d) >= 0.15:
            ch.append({"side": k[0], "label": k[1], "before": round(b.get(k, 0), 2), "now": round(a.get(k, 0), 2), "d": d})
    ch.sort(key=lambda x: -abs(x["d"]))
    return {"this_games": len(this), "last_games": len(last), "more": [x for x in ch if x["d"] > 0][:limit],
            "less": [x for x in ch if x["d"] < 0][:limit]}
