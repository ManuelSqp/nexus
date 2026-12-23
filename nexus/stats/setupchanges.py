"""5.56: your VALORANT sens and crosshair over time (the Nexus app sends them when they change, 4.71) and your games
before and after each change: ACS, K/D, KAST and headshots of the WINDOW games before against the WINDOW after.
The games on each side are only those played with that setting: they stop at the next change (see effects).
Kept per player in stats/setup_history.json."""
from __future__ import annotations

import json
import time
from pathlib import Path
from .. import atomic

WINDOW = 15
KEEP = 100


def path(sdir: Path) -> Path:
    return Path(sdir) / "setup_history.json"


def read(sdir: Path) -> list[dict]:
    try:
        d = json.loads(path(sdir).read_text())
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def note(sdir: Path, sens, crosshair, crosshair_name: str = "", now: float | None = None) -> dict | None:
    """Keeps the settings when sens or crosshair changed since the last time. -> the change, or None."""
    hist = read(sdir)
    xh = json.dumps(crosshair, sort_keys=True) if crosshair else ""
    last = hist[-1] if hist else None
    if last and last.get("sens") == sens and last.get("xh") == xh:
        return None
    entry = {"at": int(now or time.time()), "sens": sens, "xh": xh, "xh_name": crosshair_name or ""}
    hist = (hist + [entry])[-KEEP:]
    path(sdir).parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json(path(sdir), hist)
    return entry


def _numbers(rows: list[dict]) -> dict:
    n = len(rows)
    if not n:
        return {"games": 0}
    full = [r for r in rows if r.get("source") == "full"]
    rounds = sum(r.get("rounds") or 0 for r in full)
    shots = [sum(x) for x in zip(*[r.get("shots") or [0, 0, 0] for r in full])] if full else [0, 0, 0]
    return {"games": n, "acs": round(sum(r.get("acs") or 0 for r in rows) / n),
            "kd": round(sum(r.get("kills") or 0 for r in rows) / max(1, sum(r.get("deaths") or 0 for r in rows)), 2),
            "kast": round(100 * sum(r.get("kast") or 0 for r in full) / rounds) if rounds else None,
            "hs": round(100 * shots[0] / sum(shots)) if sum(shots) else None}


def _played(hist: list[dict], times: list[float]) -> list[dict]:
    """Without the settings no game was played with (tried out and changed again before the next game). The first one
    and the current one stay."""
    return [h for i, h in enumerate(hist) if i in (0, len(hist) - 1) or any(h["at"] <= t < hist[i + 1]["at"] for t in times)]


def effects(hist: list[dict], rows: list[dict]) -> list[dict]:
    """Per change (the first entry is where it started, no change): what changed and the games around it, newest
    first. -> [{at, what: [str], before: numbers, after: numbers, enough}]
    The games stop at the sens change before and after this one, so no side mixes two sens values. A crosshair change
    also stops at the crosshair changes around it; a sens change goes on past those."""
    from datetime import datetime

    def ts(r):
        try:
            return datetime.fromisoformat(str(r.get("started_at")).replace("Z", "+00:00")).timestamp()
        except ValueError:
            return 0
    rs = sorted(((ts(r), r) for r in rows), key=lambda x: x[0])
    hist = _played(hist, [t for t, _ in rs])
    changes = []
    for prev, cur in zip(hist, hist[1:]):
        kinds = {k for k in ("sens", "xh") if prev.get(k) != cur.get(k)}
        if kinds:                                        # none: back to the old setting before a game was played
            changes.append((prev, cur, kinds))
    out = []
    for i, (prev, cur, kinds) in enumerate(changes):
        what = []
        if "sens" in kinds:
            what.append(f"sens {prev.get('sens')} → {cur.get('sens')}")
        if "xh" in kinds:
            what.append("crosshair" + (f" → {cur['xh_name']}" if cur.get("xh_name") else ""))
        stops = kinds | {"sens"}
        lo = max((c["at"] for _, c, k in changes[:i] if k & stops), default=float("-inf"))
        hi = min((c["at"] for _, c, k in changes[i + 1:] if k & stops), default=float("inf"))
        b = _numbers([r for t, r in rs if lo <= t < cur["at"]][-WINDOW:])
        a = _numbers([r for t, r in rs if cur["at"] <= t < hi][:WINDOW])
        out.append({"at": cur["at"], "what": what, "before": b, "after": a,
                    "enough": b["games"] >= 5 and a["games"] >= 5})
    return out[::-1]
