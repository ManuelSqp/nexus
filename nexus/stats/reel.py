"""The mistake reel (5.116): your week in its 5 costliest deaths and 3 best plays.

Picked by win chance (stats/winprob.py): the deaths that took the most from your team, and the kills and plants
that added the most. Each with one sentence why it mattered, a minimap of everyone at that moment (from the kill's
positions), and, when the match has a report with video, its clip (cut on first play, like every clip).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import deathreview, winprob

DEATHS, PLAYS = 5, 3
MIN_COST = 0.05
BEFORE_S = {"death": 7, "play": 4}
CLIP_S = 10


def _alive(match, rnd, t_ms: int) -> dict[str, int]:
    alive = {t: len(match.players_on(t)) for t in match.teams}
    for k in rnd.kills:
        if k.t_round_ms < t_ms and k.victim_team in alive:
            alive[k.victim_team] -= 1
    return alive


def _dots(match, rnd, m: dict, me: str, uv) -> list[dict]:
    """Everyone's position at that moment on the minimap (0..1), from the kill's or the plant's snapshot."""
    if uv is None:
        return []
    if m["kind"] == "plant":
        locs, extra = (rnd.plant.player_locations if rnd.plant else []), []
    else:
        k = next((k for k in rnd.kills if k.t_round_ms == m["t"] and k.victim == m["target"]), None)
        if k is None:
            return []
        locs, extra = k.player_locations, [(k.victim, k.victim_team, k.victim_x, k.victim_y, True)]
    team = match.players[me].team
    out = []
    for pu, tm, x, y, dead in [(p.puuid, p.team, p.x, p.y, False) for p in locs] + extra:
        try:
            u, v = uv(x, y)
        except Exception:                            # noqa: BLE001
            continue
        out.append({"u": round(u, 4), "v": round(v, 4), "us": tm == team, "me": pu == me, "dead": dead})
    return out


def _why(match, rnd, m: dict, me: str, kind: str, near: float | None) -> str:
    team = match.players[me].team
    opp = next((t for t in match.teams if t != team), "")
    a = _alive(match, rnd, m["t"])
    state = f"{a.get(team, 0)}v{a.get(opp, 0)}"
    pct = abs(m["delta"]) * 100
    if kind == "death":
        alone = " alone, no teammate near enough to trade" if near is None or near > deathreview.TRADE_M else ""
        return f"You died{alone} at {state}: your team's chance to win the round fell by {pct:.0f} %."
    what = "Your plant" if m["kind"] == "plant" else ("Opening kill" if state.endswith("v5") and a.get(team) == 5 else "Your kill")
    return f"{what} at {state}: +{pct:.0f} % chance to win the round."


def week(rows: list[dict], cache_dir: Path, puuid: str, load, since: datetime, until: datetime,
         job_for=None, uv_for=None) -> dict:
    """rows newest first; job_for(match_id) -> (job id, report json path) or None; uv_for(map_id, name) -> fn or None.
    -> {"deaths": [...], "plays": [...], "games": n, "since", "until"}"""
    table = winprob.table(cache_dir)
    cands_d, cands_p, n = [], [], 0
    for r in rows:
        try:
            when = datetime.fromisoformat(str(r.get("started_at", "")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if not (since <= when < until) or r.get("source") != "full":
            continue
        f = Path(cache_dir) / "matches" / f"{r['match_id']}.json"
        try:
            m = load(f)
        except Exception:                            # noqa: BLE001 (not cached)
            continue
        if puuid not in m.players:
            continue
        n += 1
        uv = uv_for(m.map_id, m.map_name) if uv_for else None
        job = job_for(r["match_id"]) if job_for else None
        starts = {}
        if job:
            try:
                rep = json.loads(Path(job[1]).read_text(encoding="utf-8"))
                starts = {int(x.get("number") or 0): (x.get("vod") or {}).get("start") for x in rep.get("rounds") or []}
            except (OSError, ValueError):
                starts = {}
        near = {(d["round"], d["t"]): d["near"] for d in deathreview.deaths(m, puuid, table)}
        base = {"match_id": r["match_id"], "map": r.get("map") or m.map_name, "agent": r.get("agent", ""),
                "date": when.strftime("%d.%m."), "score": r.get("score", "")}

        def item(mm, kind):
            rnd = m.rounds[mm["round"] - 1]
            t_s = mm["t"] / 1000
            st = starts.get(mm["round"])
            clip = None
            if job and st is not None:
                clip = {"job": job[0], "t": round(max(0.0, st + t_s - BEFORE_S[kind]), 1), "n": CLIP_S}
            return {**base, "kind": kind, "round": mm["round"], "at": f"{int(t_s // 60)}:{int(t_s % 60):02d}",
                    "value": abs(mm["delta"]), "why": _why(m, rnd, mm, puuid, kind, near.get((mm["round"], round(t_s)))),
                    "dots": _dots(m, rnd, mm, puuid, uv), "clip": clip}
        for d in winprob.death_costs(m, puuid, table):
            if d["cost"] >= MIN_COST:
                cands_d.append(item(d, "death"))
        for p in winprob.plays(m, puuid, table):
            if p["delta"] >= MIN_COST:
                cands_p.append(item(p, "play"))
    return {"deaths": sorted(cands_d, key=lambda x: -x["value"])[:DEATHS],
            "plays": sorted(cands_p, key=lambda x: -x["value"])[:PLAYS], "games": n,
            "since": since, "until": until}


def bounds(weeks_back: int = 0, now: datetime | None = None) -> tuple[datetime, datetime]:
    """The last 7 days (weeks_back=0), or the 7 days before that (1) ..."""
    now = now or datetime.now(timezone.utc)
    until = now - timedelta(days=7 * weeks_back)
    return until - timedelta(days=7), until
