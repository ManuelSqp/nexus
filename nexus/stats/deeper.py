"""5.80: deeper looks at a player's games (Stats › Deeper) and the team's rounds (Team › Rounds › What wins rounds):

- utility: abilities used per round, by agent (Riot's ability counts per game);
- positioning drift: where you defend now against a month ago (the site of your defense rounds);
- patches: your agents' win rate and ACS per patch;
- stronger and weaker lobbies: how you do against higher and lower ranked opponents than you;
- win conditions: what your won rounds have in common (first kill, plant, trading the first death).
Plain data: game rows (stats/games.py) and [(Match, team)]."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from .heatmonth import _when

SLOTS = ("c", "q", "e", "x")
SLOT_NAME = {"c": "C", "q": "Q", "e": "E", "x": "ult"}


def _pct(a: int, b: int) -> int | None:
    return round(100 * a / b) if b else None


def utility(rows: list[dict], min_games: int = 3) -> list[dict]:
    """[{agent, games, per_round: {c,q,e,x}, total}] for agents with min_games games that know their casts."""
    by: dict[str, list] = defaultdict(lambda: [0, 0, Counter()])
    for r in rows:
        c = r.get("casts")
        if not isinstance(c, dict) or not r.get("rounds") or not r.get("agent"):
            continue
        e = by[r["agent"]]
        e[0] += 1
        e[1] += r["rounds"]
        for s in SLOTS:
            e[2][s] += int(c.get(s) or c.get(f"ability{s}") or 0)
    out = []
    for a, (g, rounds, cs) in by.items():
        if g < min_games:
            continue
        pr = {s: round(cs[s] / rounds, 2) for s in SLOTS}
        out.append({"agent": a, "games": g, "per_round": pr, "total": round(sum(pr.values()), 2)})
    return sorted(out, key=lambda x: -x["games"])


def drift(rows: list[dict], now: datetime | None = None, days: int = 30) -> list[dict]:
    """Where you defend (share of your defense rounds per site), the last `days` against the `days` before:
    [{map, site, before, now}] for changes of 15 points or more."""
    now = now or datetime.now(timezone.utc)
    a, b = now - timedelta(days=days), now - timedelta(days=2 * days)
    cur: dict[str, Counter] = defaultdict(Counter)
    old: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        d = _when(r)
        if d is None or not r.get("def_zones") or not r.get("map"):
            continue
        tgt = cur if d >= a else old if d >= b else None
        if tgt is not None:
            tgt[r["map"]].update(r["def_zones"])
    out = []
    for m in set(cur) & set(old):
        nc, no = sum(cur[m].values()), sum(old[m].values())
        if nc < 6 or no < 6:
            continue
        for site in set(cur[m]) | set(old[m]):
            x, y = round(100 * old[m][site] / no), round(100 * cur[m][site] / nc)
            if abs(y - x) >= 15:
                out.append({"map": m, "site": site, "before": x, "now": y})
    return sorted(out, key=lambda z: -abs(z["now"] - z["before"]))


def _pkey(p: str) -> tuple:
    try:
        return tuple(int(x) for x in str(p).split(".")[:2])
    except ValueError:
        return (0, 0)


def patches(rows: list[dict], min_games: int = 3) -> list[dict]:
    """[{agent, rows: [{patch, games, win, acs}]}] for agents played on 2+ patches (oldest patch first)."""
    by: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r.get("agent") and r.get("patch") and r.get("won") is not None:
            by[r["agent"]][r["patch"]].append(r)
    out = []
    for a, ps in by.items():
        ok = {p: rs for p, rs in ps.items() if len(rs) >= min_games}
        if len(ok) < 2:
            continue
        out.append({"agent": a, "rows": [{"patch": p, "games": len(rs), "win": _pct(sum(1 for x in rs if x["won"]), len(rs)),
                                          "acs": round(sum(x.get("acs") or 0 for x in rs) / len(rs))}
                                         for p, rs in sorted(ok.items(), key=lambda kv: _pkey(kv[0]))]})
    return out


def lobbies(rows: list[dict]) -> list[dict]:
    """By the opponents' average rank against yours: stronger (2+ tiers above), even, weaker (2+ below).
    [{key, label, games, win, acs}]"""
    bins = {"stronger": [], "even": [], "weaker": []}
    for r in rows:
        a, b = r.get("own_tier") or 0, r.get("opp_tier") or 0
        if not a or not b or r.get("won") is None:
            continue
        k = "stronger" if b - a >= 2 else "weaker" if a - b >= 2 else "even"
        bins[k].append(r)
    label = {"stronger": "Stronger lobbies (2+ ranks above you)", "even": "About your rank", "weaker": "Weaker lobbies (2+ ranks below)"}
    return [{"key": k, "label": label[k], "games": len(v), "win": _pct(sum(1 for x in v if x["won"]), len(v)),
             "acs": round(sum(x.get("acs") or 0 for x in v) / len(v)) if v else None} for k, v in bins.items() if v]


def win_conditions(items: list) -> list[dict]:
    """What the won rounds have in common: [{what, rounds, win}] — your win rate in rounds with that, best first."""
    cond: dict[str, list[int]] = {k: [0, 0] for k in ("first_kill", "first_death", "first_death_traded", "plant", "plant_fast",
                                                       "two_up", "two_down")}
    for m, team in items:
        for rnd in m.rounds:
            ks = sorted(rnd.kills or [], key=lambda k: k.t_round_ms)
            if not ks:
                continue
            won = rnd.winning_team == team
            hits = set()
            hits.add("first_kill" if ks[0].killer_team == team else "first_death")
            if ks[0].victim_team == team and any(x.victim == ks[0].killer and x.t_round_ms - ks[0].t_round_ms <= 5000 for x in ks[1:]):
                hits.add("first_death_traded")
            diff = 0
            for k in ks[:3]:
                diff += 1 if k.killer_team == team else -1
                if diff >= 2:
                    hits.add("two_up")
                if diff <= -2:
                    hits.add("two_down")
            p = rnd.plant
            if p is not None and rnd.side_of(team) == "attack" and (p.team == team or not p.team):
                hits.add("plant")
                if p.t_round_ms <= 45000:
                    hits.add("plant_fast")
            for h in hits:
                cond[h][0] += 1
                cond[h][1] += won
    names = {"first_kill": "You got the first kill", "first_death": "You died first", "first_death_traded": "You died first but traded it",
             "plant": "You planted (attack)", "plant_fast": "You planted in the first 45 s", "two_up": "Two kills up early",
             "two_down": "Two kills down early"}
    out = [{"what": names[k], "rounds": n, "win": _pct(w, n)} for k, (n, w) in cond.items() if n >= 5]
    return sorted(out, key=lambda x: -(x["win"] or 0))


# ---------------------------------------------------------------- 5.81: the team's agent pool
def agent_pool(players: list[tuple[str, list[dict]]], days: int = 90, now: datetime | None = None) -> dict:
    """Who plays which agent how well, the last `days`: {agents: [...], rows: [{name, cells: {agent: {games, win,
    level}}}]}. level: main (10+ games, half won or more), plays (3+), tried."""
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=days)
    rows, agents = [], Counter()
    for name, rs in players:
        by: dict[str, list] = defaultdict(list)
        for r in rs:
            d = _when(r)
            if d and d >= since and r.get("agent") and r.get("won") is not None:
                by[r["agent"]].append(r)
        cells = {}
        for a, xs in by.items():
            w = _pct(sum(1 for x in xs if x["won"]), len(xs))
            cells[a] = {"games": len(xs), "win": w, "level": "main" if len(xs) >= 10 and (w or 0) >= 50 else "plays" if len(xs) >= 3 else "tried"}
            agents[a] += len(xs)
        rows.append({"name": name, "cells": cells})
    return {"agents": [a for a, _ in agents.most_common()], "rows": rows}
