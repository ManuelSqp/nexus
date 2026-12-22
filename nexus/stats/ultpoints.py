"""5.139.0: ultimates and their orbs, exactly, from the replay files.

A replay has every player's ultimate points at every moment and every orb with its place and the moment somebody took
it (nexus/replayfile.py _ult_points, _orbs). Per player and round:
- the points when the round went live, whether the ultimate was used, and when;
- the orbs he took, and whether he died within ORB_M metres of one that was still lying there.

What an ultimate costs isn't looked up: it's what a player had right before using it (costs()), so it stays right when
a patch changes it. Points also drop to 0 for everybody at the side switch: that isn't a use."""
from __future__ import annotations

import math
from collections import defaultdict

ORB_M = 6.0
TAKEN_MS = 120               # the orb disappears and the point arrives in the same moment
SWITCH = 4                   # this many players losing their points at once: the side switch
NEAR_MS = 250


def _points_at(seq: list, t: float) -> int:
    v = 0
    for x in seq:
        if x[0] > t:
            break
        v = x[1]
    return v


def _drops(ult: dict[str, list]) -> dict[str, list[tuple[int, int]]]:
    """{player: [(time, points before)]}: ultimates used. The side switch (everybody at once) is left out."""
    all_: dict[str, list] = defaultdict(list)
    for p, seq in ult.items():
        for a, b in zip(seq, seq[1:]):
            if b[1] < a[1]:
                all_[p].append((b[0], a[1]))
    times = sorted(t for v in all_.values() for t, _ in v)
    return {p: [(t, n) for t, n in v if sum(1 for x in times if abs(x - t) <= NEAR_MS) < SWITCH] for p, v in all_.items()}


def match_ults(match, data: dict, offsets: dict[int, int]) -> dict | None:
    """{"players": {puuid: [[round, side, won, points at the start, used at (s) or None, orbs taken, died near an orb]]},
    "costs": {agent: points}} or None when the replay doesn't have the points."""
    if not data.get("ult"):
        return None
    known = {p.lower(): p for p in match.players}
    ult = {known[s.lower()]: v for s, v in data["ult"].items() if s.lower() in known}
    if not ult:
        return None
    pos = {known[s.lower()]: v for s, v in (data.get("pos") or {}).items() if s.lower() in known}
    drops = _drops(ult)
    gains = [(b[0], p) for p, seq in ult.items() for a, b in zip([[0, 0, 0], *seq], seq) if b[2] > a[2]]
    starts = {int(n): int(t) for n, t in data.get("rounds") or []}
    orbs = data.get("orbs") or []

    def near(p: str, t: float, x: float, y: float) -> float:
        best = min(pos.get(p) or [], key=lambda q: abs(q[0] - t), default=None)
        return math.hypot(best[1] - x, best[2] - y) / 100 if best and abs(best[0] - t) <= 1500 else math.inf
    taken: dict[tuple, int] = defaultdict(int)
    for o in orbs:
        if o[1] is None:
            continue
        who = [p for t, p in gains if abs(t - o[1]) <= TAKEN_MS]
        if not who:
            continue                                     # it went with the end of the round: nobody took it
        p = min(who, key=lambda q: near(q, o[1], o[2], o[3])) if len(who) > 1 else who[0]
        rnd = max((n for n, t in starts.items() if t <= o[1]), default=None)
        if rnd is not None:
            taken[(p, rnd)] += 1
    out: dict[str, list] = {p: [] for p in ult}
    for r in match.rounds:
        off = offsets.get(r.index)
        if off is None:
            continue
        end = starts.get(r.index + 1, math.inf)
        died = {}
        for k in r.kills:
            t = off + k.t_round_ms
            if any(o[0] <= t and (o[1] is None or o[1] > t) and math.hypot(k.victim_x - o[2], k.victim_y - o[3]) / 100 <= ORB_M
                   for o in orbs):
                died[k.victim] = 1
        for p in out:
            team = match.players[p].team
            used = next((round((t - off) / 1000, 1) for t, _ in drops.get(p, []) if starts.get(r.index, off) <= t < end), None)
            out[p].append([r.index, r.side_of(team), int(r.winning_team == team), _points_at(ult[p], off), used,
                           taken.get((p, r.index), 0), died.get(p, 0)])
    costs: dict[str, list] = defaultdict(list)
    for p, v in drops.items():
        costs[match.players[p].agent] += [n for _, n in v]
    return {"players": out, "costs": {a: max(v) for a, v in costs.items() if v}}


def learn_costs(matches: list[dict]) -> dict[str, int]:
    """What each agent's ultimate costs, from every use in these matches (newest first: the newest value counts)."""
    out: dict[str, int] = {}
    for m in matches:
        for a, n in (m.get("costs") or {}).items():
            out.setdefault(a, n)
    return out


def player(games: list[tuple[dict, dict, str, str]], puuid: str, costs: dict[str, int]) -> dict | None:
    """games: [(row, match_ults, agent, map)] newest first. -> the numbers for the page and the coach, None without
    any. "waited": rounds an ultimate was ready before it was used; "sat": the longest; "lost_ready": rounds lost with
    the ultimate ready at the start and not used; "left": ultimates ready and never used (match or half over)."""
    n = {"games": 0, "rounds": 0, "ready": 0, "used": 0, "used_won": 0, "kept_won": 0, "orbs": 0, "orb_deaths": 0, "left": 0}
    waits: list[int] = []
    kept_for: list[int] = []                             # rounds the ones never used were ready
    lost: list[dict] = []
    for row, m, agent, mp in games:
        rs = (m.get("players") or {}).get(puuid)
        if not rs:
            continue
        n["games"] += 1
        cost = costs.get(agent)
        waited = 0
        for rnd, side, won, pts, used, orbs, died in rs:
            n["rounds"] += 1
            n["orbs"] += orbs
            n["orb_deaths"] += died
            ready = cost is not None and pts >= cost
            if used is not None:
                waits.append(waited + (1 if ready else 0))
                waited = 0
            if ready:
                n["ready"] += 1
                if used is not None:
                    n["used"] += 1
                    n["used_won"] += won
                else:
                    waited += 1
                    n["kept_won"] += won
                    if not won:
                        lost.append({"date": (row.get("started_at") or "")[:10], "map": mp, "agent": agent, "round": rnd + 1,
                                     "side": side, "waited": waited, "match_id": row.get("match_id")})
            elif used is None and cost is not None and pts < cost:
                if waited:                               # the side switch took it: never used
                    n["left"] += 1
                    kept_for.append(waited)
                waited = 0
        if waited:
            n["left"] += 1
            kept_for.append(waited)
    if not n["games"]:
        return None
    kept = n["ready"] - n["used"]
    return {**n, "kept": kept, "wait": round(sum(waits) / len(waits), 1) if waits else None, "sat": max(waits + kept_for, default=0),
            "uses": len(waits), "used_wr": n["used_won"] / n["used"] if n["used"] else None,
            "kept_wr": n["kept_won"] / kept if kept else None, "lost_ready": lost,
            "orbs_game": round(n["orbs"] / n["games"], 1)}


def lines(d: dict | None) -> list[str]:
    """What stands out, in plain words (page and coach)."""
    if not d or d["rounds"] < 20:
        return []
    out = []
    if d["ready"] >= 5:
        out.append(f"Your ultimate was ready at the start of {d['ready']} rounds; you used it in {d['used']} of them.")
    if d["wait"] is not None and d["uses"] >= 3 and d["wait"] >= 2:
        out.append(f"Once ready, it waited {d['wait']} rounds on average before you used it (longest: {d['sat']}).")
    if d["lost_ready"] and len(d["lost_ready"]) >= 3:
        out.append(f"{len(d['lost_ready'])} rounds were lost with your ultimate ready and unused.")
    if d["left"] >= 2:
        out.append(f"{d['left']} ultimates were ready and never used before the half or the match was over.")
    if d["orb_deaths"] >= 3:
        out.append(f"You died {d['orb_deaths']} times within {ORB_M:.0f} m of an orb that was still there.")
    return out


def team(games: list[tuple[dict, set]], names: dict[str, str]) -> list[dict]:
    """games: [(match_ults, our puuids in it)] -> who takes the orbs: [{name, games, orbs, deaths, per_game}]."""
    out: dict[str, dict] = {}
    for m, ours in games:
        for p in ours:
            rs = (m.get("players") or {}).get(p)
            if not rs:
                continue
            e = out.setdefault(p, {"name": names.get(p, "?"), "games": 0, "orbs": 0, "deaths": 0})
            e["games"] += 1
            e["orbs"] += sum(r[5] for r in rs)
            e["deaths"] += sum(r[6] for r in rs)
    for e in out.values():
        e["per_game"] = round(e["orbs"] / e["games"], 1)
    return sorted(out.values(), key=lambda e: -e["per_game"])
