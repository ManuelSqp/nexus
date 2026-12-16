"""A coach that proves itself (5.117): every focus is an experiment, measured on your next games.

A focus ("die less alone", "fewer opening deaths" ...) starts an experiment: what it measures is counted in your
BASELINE games before the start and in your next GAMES games after it, from every game with round data (not only
the coached ones). When those games are played, a two-proportion test says whether the change is likely real:

- **better** (and likely real, p < 0.1): the tip worked; keep the habit, next focus;
- **better, could be chance**: a little better, not sure yet;
- **no change** or **worse**: the tip didn't help (retired: try another way, e.g. a drill or a different focus).

What can be measured (per game, from the match data):
  isolated     share of your deaths with no teammate within 15 m (lower is better)
  untraded     share of your deaths nobody traded within 3 s (lower)
  opening      share of rounds where you died first (lower)
  post_plant   share of your post-plants (attack, you alive at the plant) won (higher)
  retake       share of your retakes (defense, you alive at their plant) won (higher)

Reports start one by themselves (their first focus that can be measured), or you start one on the page.
Stored per player in stats/experiments.json.
"""
from __future__ import annotations

import json
import math
import time
from datetime import datetime
from pathlib import Path

from .. import atomic
from . import deathreview, latereview

GAMES = 15
BASELINE = 15
P_REAL = 0.10
METRICS = {
    "isolated": ("Deaths alone", "of your deaths had no teammate within 15 m", False),
    "untraded": ("Untraded deaths", "of your deaths weren't traded", False),
    "opening": ("Opening deaths", "of rounds you died first", False),
    "post_plant": ("Post-plants won", "of your post-plants won", True),
    "retake": ("Retakes won", "of your retakes won", True),
}
FROM_FINDING = {"isolated": "isolated", "untraded": "untraded", "opening": "opening", "post_plant": "post_plant",
                "retake": "retake"}


def counts(match, puuid: str) -> dict[str, list[int]]:
    """One game: metric -> [hits, out of]."""
    ds = deathreview.deaths(match, puuid)
    opening = 0
    for rnd in match.rounds:
        first = min(rnd.kills, key=lambda k: k.t_round_ms, default=None)
        if first is not None and first.victim == puuid:
            opening += 1
    sit = latereview.situations(match, puuid)
    pp = [s for s in sit if s["kind"] == "postplant"]
    rt = [s for s in sit if s["kind"] == "retake"]
    return {"isolated": [sum(1 for d in ds if d["isolated"]), len(ds)],
            "untraded": [sum(1 for d in ds if not d["traded"]), len(ds)],
            "opening": [opening, len(match.rounds)],
            "post_plant": [sum(1 for s in pp if s["won"]), len(pp)],
            "retake": [sum(1 for s in rt if s["won"]), len(rt)]}


def _when(r: dict) -> float:
    try:
        return datetime.fromisoformat(str(r.get("started_at", "")).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _sum(games: list[dict], metric: str) -> list[int]:
    h = sum(g[metric][0] for g in games)
    n = sum(g[metric][1] for g in games)
    return [h, n]


def z_test(a: list[int], b: list[int]) -> tuple[float, float]:
    """Two proportions, a (before) and b (after): (difference after - before, two-sided p)."""
    (h1, n1), (h2, n2) = a, b
    if not n1 or not n2:
        return 0.0, 1.0
    p1, p2 = h1 / n1, h2 / n2
    p = (h1 + h2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return p2 - p1, 1.0
    z = (p2 - p1) / se
    return p2 - p1, math.erfc(abs(z) / math.sqrt(2))


def verdict(metric: str, before: list[int], after: list[int]) -> dict:
    diff, p = z_test(before, after)
    higher_better = METRICS[metric][2]
    better = diff > 0 if higher_better else diff < 0
    if abs(diff) < 0.02:
        kind = "same"
    elif better:
        kind = "better" if p < P_REAL else "maybe"
    else:
        kind = "worse"
    return {"kind": kind, "diff": round(diff, 3), "p": round(p, 3),
            "before": round(before[0] / before[1], 3) if before[1] else None,
            "after": round(after[0] / after[1], 3) if after[1] else None}


class Experiments:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> list[dict]:
        try:
            d = json.loads(self.path.read_text())
            return d if isinstance(d, list) else []
        except (OSError, ValueError):
            return []

    def save(self, xs: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_json(self.path, xs[-50:])

    def start(self, metric: str, why: str = "", now: float | None = None) -> dict | None:
        """A new experiment for this metric, unless one is running for it already."""
        if metric not in METRICS:
            return None
        xs = self.load()
        if any(x["metric"] == metric and x["status"] == "running" for x in xs):
            return None
        x = {"id": f"{metric}-{int(now or time.time())}", "metric": metric, "why": why[:200],
             "at": int(now or time.time()), "status": "running"}
        xs.append(x)
        self.save(xs)
        return x

    def stop(self, xid: str) -> None:
        xs = self.load()
        for x in xs:
            if x["id"] == xid and x["status"] == "running":
                x["status"] = "stopped"
        self.save(xs)

    def update(self, game_counts: list[tuple[float, dict]]) -> list[dict]:
        """game_counts: [(started_at timestamp, counts(...))] of your games with round data. Each experiment gets
        its baseline (the BASELINE games before it) and progress; one with GAMES games after it gets its verdict."""
        xs = self.load()
        games = sorted(game_counts, key=lambda g: g[0])
        for x in xs:
            before = [c for t, c in games if t < x["at"]][-BASELINE:]
            after = [c for t, c in games if t >= x["at"]][:GAMES]
            x["games_before"], x["games_after"] = len(before), len(after)
            x["before"], x["after"] = _sum(before, x["metric"]), _sum(after, x["metric"])
            if x["status"] == "running" and len(after) >= GAMES:
                x["status"] = "done"
                x["result"] = verdict(x["metric"], x["before"], x["after"])
                x["done_at"] = int(time.time())
        self.save(xs)
        return xs


def view(x: dict) -> dict:
    """For the page: labels and rates as percentages."""
    label, unit, higher = METRICS[x["metric"]]
    rate = (lambda c: round(100 * c[0] / c[1]) if c and c[1] else None)  # noqa: E731
    return {**x, "label": label, "unit": unit, "higher": higher, "before_pct": rate(x.get("before")),
            "after_pct": rate(x.get("after")), "left": max(0, GAMES - x.get("games_after", 0))}


def refresh(exps: Experiments, rows: list[dict], cache_dir: Path, puuid: str, load, limit: int = 80) -> list[dict]:
    """Count the metrics of your newest games with round data (each game once: kept next to the experiments) and
    update every experiment."""
    cpath = exps.path.with_name("experiment_counts.json")
    try:
        known = json.loads(cpath.read_text())
    except (OSError, ValueError):
        known = {}
    out = []
    for r in sorted((r for r in rows if r.get("source") == "full" and r.get("match_id")), key=_when, reverse=True)[:limit]:
        mid = r["match_id"]
        if mid not in known:
            try:
                m = load(Path(cache_dir) / "matches" / f"{mid}.json")
            except Exception:                      # noqa: BLE001 (not cached)
                continue
            if puuid not in m.players:
                continue
            known[mid] = counts(m, puuid)
        out.append((_when(r), known[mid]))
    try:
        cpath.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_json(cpath, {k: v for k, v in known.items() if k in {r.get("match_id") for r in rows}})
    except OSError:
        pass
    return exps.update(out)


def from_report(profile_dir: Path, match_id: str, map_name: str = "") -> dict | None:
    """After a report: its first focus that can be measured becomes an experiment (none if one already runs for it).
    The focus is what the coach saved in notes/findings_history.json for that match."""
    try:
        hist = json.loads((Path(profile_dir) / "notes" / "findings_history.json").read_text())
    except (OSError, ValueError):
        return None
    h = next((h for h in hist if isinstance(h, dict) and h.get("match_id") == match_id), None) if isinstance(hist, list) else None
    metric = next((FROM_FINDING[k] for k in (h or {}).get("focus") or [] if k in FROM_FINDING), None)
    if not metric:
        return None
    try:
        return Experiments(Path(profile_dir) / "stats" / "experiments.json").start(
            metric, f"from the report on {map_name}" if map_name else "from a report")
    except OSError:
        return None
