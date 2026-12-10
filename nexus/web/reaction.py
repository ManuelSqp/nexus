"""5.55: a reaction-time test (Practice › Reaction): the box turns green after a random wait, click as fast as you
can; five tries, the median counts. Too early is a try lost. Kept per player in stats/reaction.json."""
from __future__ import annotations

import json
import statistics
import threading
import time

from flask import abort, jsonify, render_template, request
from .. import atomic

TRIES = 5
KEEP = 300
_lock = threading.Lock()


def clean(ms) -> list[int] | None:
    """The page's times (ms) -> the plausible ones (100-1500 ms), None for fewer than three."""
    if not isinstance(ms, list):
        return None
    out = [int(x) for x in ms[:TRIES] if isinstance(x, (int, float)) and 100 <= x <= 1500]
    return out if len(out) >= 3 else None


def summary(runs: list[dict]) -> dict:
    """{best, last, avg10 (median of the last 10 sessions' medians), sessions, trend}."""
    if not runs:
        return {"sessions": 0}
    meds = [r["median"] for r in runs]
    last10, before = meds[-10:], meds[-20:-10]
    return {"sessions": len(runs), "best": min(meds), "last": meds[-1], "avg10": round(statistics.median(last10)),
            "before": round(statistics.median(before)) if before else None}


def register(app, store, sr, view_profile) -> None:
    def path(pid: int):
        return sr.games(pid).path.parent / "reaction.json"

    def read(pid: int) -> list[dict]:
        try:
            return json.loads(path(pid).read_text()).get("runs", [])
        except (OSError, ValueError):
            return []

    @app.get("/profiles/<int:pid>/reaction")
    def reaction(pid: int):
        p, can_edit = view_profile(pid)
        runs = read(pid)
        return render_template("reaction.html", p=p, active_pid=pid, can_edit=can_edit, s=summary(runs),
                               runs=list(reversed(runs[-15:])), tries=TRIES)

    @app.post("/api/profiles/<int:pid>/reaction")
    def reaction_save(pid: int):
        _p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        ms = clean((request.get_json(silent=True) or {}).get("ms"))
        if ms is None:
            return jsonify(error="At least three clean tries, please."), 400
        run = {"at": int(time.time()), "ms": ms, "median": int(statistics.median(ms))}
        with _lock:
            runs = (read(pid) + [run])[-KEEP:]
            path(pid).parent.mkdir(parents=True, exist_ok=True)
            atomic.write_json(path(pid), {"runs": runs})
        return jsonify(ok=True, run=run, summary=summary(runs))
