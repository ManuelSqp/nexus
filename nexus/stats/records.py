"""5.54: goals and records.

- rank goal: a target rank (and optionally a day), how far away in points (one tier = 100) and how many ranked games
  that is at your pace (the average points per game over your last PACE_GAMES ranked games);
- record book: a player's bests (most kills, best ACS, best K/D in a match, longest win streak, best daily range
  challenge and range session) and a team's (longest win streak together, biggest win, most kills by one player);
- agent to learn: how the agent Roles suggests is going (games on it, its numbers against your mains, ready or not).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from . import rank as rk
from .. import atomic

PACE_GAMES = 20
READY_GAMES = 10          # games on the agent to learn before it can count as learned
READY_GAP = 0.05          # … and KAST at most this far below your mains


# ---------------------------------------------------------------- rank goal
def goal_path(sdir: Path) -> Path:
    return Path(sdir) / "rank_goal.json"


def read_goal(sdir: Path) -> dict | None:
    try:
        g = json.loads(goal_path(sdir).read_text())
    except (OSError, ValueError):
        return None
    return g if isinstance(g, dict) and rk.tier_id(g.get("tier")) else None


def save_goal(sdir: Path, tier: str, by: str = "") -> dict | None:
    """None (and the goal removed) when the tier isn't one."""
    p = goal_path(sdir)
    if rk.tier_id(tier) is None:
        p.unlink(missing_ok=True)
        return None
    try:
        by = date.fromisoformat(by).isoformat() if by else ""
    except ValueError:
        by = ""
    g = {"tier": rk.tier_name(rk.tier_id(tier)), "by": by}
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json(p, g)
    return g


def goal_progress(goal: dict | None, pts: list[dict], today: date | None = None) -> dict | None:
    """{tier, by, now, gap (points), pace (points per game), games (to go at that pace), days_left, per_day}."""
    if not goal or not pts:
        return None
    today = today or date.today()
    target = rk.points(rk.tier_id(goal["tier"]), 0)
    cur = pts[-1]["pts"]
    last = pts[-(PACE_GAMES + 1):]
    pace = (last[-1]["pts"] - last[0]["pts"]) / (len(last) - 1) if len(last) >= 4 else None
    gap = round(target - cur)
    out = {"tier": goal["tier"], "by": goal.get("by", ""), "now": pts[-1]["name"], "gap": gap, "reached": gap <= 0,
           "pace": None if pace is None else round(pace, 1), "games": None, "days_left": None, "per_day": None}
    if gap > 0 and pace and pace > 0:
        out["games"] = int(-(-gap // pace))
    if goal.get("by"):
        left = (date.fromisoformat(goal["by"]) - today).days
        out["days_left"] = left
        if out["games"] and left > 0:
            out["per_day"] = round(out["games"] / left, 1)
    return out


# ---------------------------------------------------------------- record book
def _best(rows, key, label, fmt=lambda v: str(v)):
    have = [r for r in rows if r.get(key) is not None]
    if not have:
        return None
    r = max(have, key=lambda r: r[key])
    return {"what": label, "value": fmt(r[key]), "map": r.get("map", ""), "agent": r.get("agent", ""),
            "when": (r.get("started_at") or "")[:10], "match_id": r.get("match_id", "")}


def streak(rows: list[dict]) -> dict | None:
    """The longest run of wins in a row (by start time)."""
    best = cur = 0
    end = None
    for r in sorted(rows, key=lambda r: str(r.get("started_at"))):
        cur = cur + 1 if r.get("won") == 1 else 0
        if cur > best:
            best, end = cur, r
    return {"what": "Longest win streak", "value": f"{best} wins", "when": (end.get("started_at") or "")[:10],
            "map": "", "agent": "", "match_id": ""} if best >= 2 else None


def player_records(rows: list[dict], daily_runs: list[dict] | None = None, range_runs: list[dict] | None = None) -> list[dict]:
    rows = [{**r, "kd": round(r["kills"] / max(1, r["deaths"]), 2) if r.get("kills") is not None else None} for r in rows]
    out = [_best(rows, "kills", "Most kills in a match"), _best(rows, "acs", "Best ACS", lambda v: f"{v:.0f}"),
           _best([r for r in rows if (r.get("kills") or 0) >= 10], "kd", "Best K/D", lambda v: f"{v:.2f}"),
           _best(rows, "adr", "Best ADR", lambda v: f"{v:.0f}"), streak(rows)]
    for runs, label in ((daily_runs, "Best daily range challenge"), (range_runs, "Most kills in a range session")):
        good = [r for r in runs or [] if (r.get("detail") or {}).get("kills") is not None]
        if good:
            b = max(good, key=lambda r: (r["detail"]["kills"], -r["detail"].get("deaths", 0)))
            out.append({"what": label, "value": f"{int(b['detail']['kills'])} kills, {int(b['detail'].get('deaths', 0))} deaths",
                        "map": b.get("map", ""), "agent": "", "when": date.fromtimestamp(b["at"]).isoformat() if b.get("at") else "",
                        "match_id": ""})
    return [x for x in out if x]


def team_records(matches: dict[str, dict], names: dict[str, str]) -> list[dict]:
    """matches: {match_id: {"won", "score", "map", "started_at", "by": {pid: row}}} (games of 2+ of the team)."""
    if not matches:
        return []
    ms = sorted(matches.values(), key=lambda m: str(m["started_at"]))
    out = []
    s = streak([{"won": m["won"], "started_at": m["started_at"]} for m in ms])
    if s:
        out.append({**s, "what": "Longest win streak together"})

    def margin(m):
        try:
            a, b = (int(x) for x in str(m["score"]).replace("–", "-").split("-"))
            return a - b
        except ValueError:
            return -99
    big = max(ms, key=margin)
    if margin(big) > 0:
        out.append({"what": "Biggest win", "value": big["score"], "map": big["map"], "agent": "", "when": big["started_at"][:10],
                    "match_id": ""})
    top = max(((pid, r, m) for m in ms for pid, r in m["by"].items()), key=lambda x: x[1].get("kills") or 0)
    out.append({"what": "Most kills by one of you", "value": f"{top[1].get('kills')} ({names.get(top[0], '?')})",
                "map": top[2]["map"], "agent": top[1].get("agent", ""), "when": top[2]["started_at"][:10], "match_id": ""})
    out.append({"what": "Matches together", "value": f"{len(ms)} ({sum(1 for m in ms if m['won'] == 1)} won)", "map": "",
                "agent": "", "when": "", "match_id": ""})
    return out


# ---------------------------------------------------------------- agent to learn
def learn_progress(agent: str | None, rows: list[dict]) -> dict | None:
    """{agent, games, mains: [agents], his: {acs, kast, win}, main: {…}, ready, left}."""
    if not agent:
        return None
    from collections import Counter

    from .roledays import perf
    on = [r for r in rows if r.get("agent") == agent]
    mains = [a for a, _n in Counter(r["agent"] for r in rows if r.get("agent") != agent).most_common(3)]
    main_rows = [r for r in rows if r.get("agent") in mains]
    a, b = perf(on), perf(main_rows)
    ready = bool(on) and len(on) >= READY_GAMES and a.get("kast") is not None and b.get("kast") is not None \
        and a["kast"] >= b["kast"] - READY_GAP
    return {"agent": agent, "games": len(on), "mains": mains, "his": a, "main": b, "ready": ready,
            "left": max(0, READY_GAMES - len(on))}
