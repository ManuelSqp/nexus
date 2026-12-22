"""5.142.0: rotations and entry order, from the replay files (the per-second paths of the ghost index).

Both are measured from the place the spike went down, so no map needs its own rules:
- **rotations** (defense rounds they planted in): the hit is clear at the first kill near that spot, or at the plant.
  Who was more than FAR_M away then had to rotate: how long until he was clearly on his way, how long until he was
  there, and whether that was before the plant. And who had been at that site early in the round and left it.
- **entry order** (attack rounds you planted in): in which order your players came within SITE_M of the spot."""
from __future__ import annotations

import math
import statistics
from collections import defaultdict
from pathlib import Path

from . import ghost, permatch

SITE_M = 20.0                # this close to the spike's spot: on the site
FAR_M = 30.0                 # further away: he has to rotate
CONTACT_M = 30.0             # a kill this close to the spot, before the plant: the hit is clear
MOVE_M = 8.0                 # this much closer than at the contact: he's on his way
EARLY_S = 20.0               # where he was early in the round
LEFT_M = 40.0
MIN_N = 5


def _dist(p, x: float, y: float) -> float:
    return math.hypot(p[1] - x, p[2] - y) / 100


def _at(path: list, t: float):
    p = min(path, key=lambda q: abs(q[0] - t), default=None)
    return p if p and abs(p[0] - t) <= 1.6 else None


def one_round(r, team: str, paths: dict[str, list]) -> dict | None:
    """paths: our players' [[t, x, y]] (world units, until death). -> {"rot": {p: [...]}, "left": [p], "order": [p]}."""
    pl = r.plant
    if not pl:
        return None
    x, y, tp = pl.x, pl.y, pl.t_round_ms / 1000
    out = {"rot": {}, "left": [], "order": [], "won": int(r.winning_team == team)}
    if r.side_of(team) == "attack":
        if pl.team != team:
            return None
        came = []
        for p, path in paths.items():
            t = next((q[0] for q in path if q[0] <= tp + 0.5 and _dist(q, x, y) <= SITE_M), None)
            if t is not None:
                came.append((t, p))
        out["order"] = [p for _, p in sorted(came)]
        return out if len(came) >= 2 else None
    near = [k.t_round_ms / 1000 for k in r.kills
            if k.t_round_ms / 1000 <= tp and math.hypot(k.victim_x - x, k.victim_y - y) / 100 <= CONTACT_M]
    t0 = min(near, default=tp)
    for p, path in paths.items():
        a = _at(path, t0)
        if a is None:
            continue                                     # dead already
        d0 = _dist(a, x, y)
        e = _at(path, EARLY_S) if t0 > EARLY_S + 5 else None
        if e and _dist(e, x, y) <= SITE_M and d0 >= LEFT_M:
            out["left"].append(p)
        if d0 <= FAR_M:
            continue
        b = _at(path, t0 - 4)
        if b is not None and _dist(b, x, y) - d0 >= MOVE_M:
            go = 0.0                                     # already on his way
        else:
            go = next((q[0] - t0 for q in path if q[0] > t0 and _dist(q, x, y) <= d0 - MOVE_M), None)
        there = next((q[0] for q in path if q[0] > t0 and _dist(q, x, y) <= SITE_M), None)
        out["rot"][p] = [None if go is None else round(go, 1), None if there is None else round(there - t0, 1),
                         int(there is not None and there <= tp), round(d0)]
    return out if out["rot"] or out["left"] else None


def one_match(match, team: str, index: list[dict], mi) -> list[dict]:
    """Every useful round of one match. index: its rounds in the ghost index."""
    by: dict[int, dict] = defaultdict(dict)
    ours = {p.puuid for p in match.players_on(team)}
    for g in index:
        if g["p"] in ours:
            by[g["r"]][g["p"]] = [[t, *mi.from_uv(u, v)] for t, u, v in g["path"]]
    return [x for r in match.rounds if r.index in by and (x := one_round(r, team, by[r.index]))]


def gather(items: list, cache_dir: Path, mi_for) -> tuple[list[dict], int]:
    """items: [(match, team)] -> (rounds, matches with a replay). Kept per match while its index file stays the same."""
    pool: dict[str, list] = defaultdict(list)
    for g in ghost.all_rounds(cache_dir):
        pool[g["m"]].append(g)
    out, n = [], 0
    for m, team in items:
        idx = pool.get(m.match_id.lower())
        mi = mi_for(m.map_id, m.map_name) if idx else None
        if not idx or mi is None:
            continue
        n += 1
        out += permatch.cached("moves", ghost.index_file(cache_dir, m.match_id), (team, len(idx)),
                               lambda m=m, team=team, idx=idx, mi=mi: (one_match(m, team, idx, mi), True))
    return out, n


def for_player(rows: list[dict], cache_dir: Path, puuid: str, load, mi_for, limit: int = 40) -> tuple[list[dict], int]:
    """The same for one player's matches (rows newest first): each match file is read once, while it stays the same."""
    pool: dict[str, list] | None = None
    out, n = [], 0
    for r in rows:
        mid = str(r.get("match_id") or "")
        f, idx_f = Path(cache_dir) / "matches" / f"{mid}.json", ghost.index_file(cache_dir, mid)
        if n >= limit or not puuid or not mid or not idx_f.is_file() or not f.is_file():
            continue

        def compute(f=f, mid=mid):
            nonlocal pool
            if pool is None:
                pool = defaultdict(list)
                for g in ghost.all_rounds(cache_dir):
                    pool[g["m"]].append(g)
            try:
                m = load(f)
                mi = mi_for(m.map_id, m.map_name)
                if mi is None:
                    return None, False
                return one_match(m, m.team_of(puuid), pool.get(mid.lower()) or [], mi), True
            except Exception:                            # noqa: BLE001 (a broken cache file: skip it)
                return None, False
        x = permatch.cached("moves-me", f, (puuid, idx_f.stat().st_mtime_ns), compute)
        if x is not None:
            n += 1
            out += x
    return out, n


def analyse(rounds: list[dict], names: dict[str, str], roles: dict[str, list[str]] | None = None) -> dict | None:
    """-> {"rotations": [{name, n, go, there, before, stayed, left}], "entry": [{name, roles, n, first, avg}],
    "lines": [[name, text, name, text ...]]}; the players in names only. None without rounds."""
    rot: dict[str, list] = defaultdict(list)
    left: dict[str, int] = defaultdict(int)
    order: dict[str, list[int]] = defaultdict(list)
    for r in rounds:
        for p, v in r["rot"].items():
            rot[p].append(v)
        for p in r["left"]:
            left[p] += 1
        for i, p in enumerate(r["order"]):
            order[p].append(i + 1)
    med = lambda xs: round(statistics.median(xs), 1) if xs else None  # noqa: E731
    a = [{"p": p, "name": names[p], "n": len(v), "go": med([x[0] for x in v if x[0] is not None]),
          "there": med([x[1] for x in v if x[1] is not None]), "before": sum(x[2] for x in v),
          "stayed": sum(1 for x in v if x[0] is None), "left": left.get(p, 0)} for p, v in rot.items() if p in names]
    b = [{"p": p, "name": names[p], "roles": (roles or {}).get(p, []), "n": len(v), "first": sum(1 for x in v if x == 1),
          "avg": round(sum(v) / len(v), 1)} for p, v in order.items() if p in names]
    if not a and not b:
        return None
    a.sort(key=lambda x: (x["go"] is None, x["go"] or 0))
    b.sort(key=lambda x: x["avg"])
    lines = []
    solid = [x for x in a if x["n"] >= MIN_N and x["go"] is not None]
    if len(solid) >= 3 and solid[-1]["go"] - solid[0]["go"] >= 3:
        lines.append([solid[0]["name"], f"starts to rotate after {solid[0]['go']} s,", solid[-1]["name"], f"after {solid[-1]['go']} s."])
    for x in a:
        if x["left"] >= 3:
            lines.append([x["name"], f"left the site that then got hit {x['left']} times."])
    for x in b:
        if "Entry" in x["roles"] and x["n"] >= MIN_N and x["first"] / x["n"] < 0.4:
            lines.append([x["name"], f"plays Entry but was first on the site in only {x['first']} of {x['n']} rounds."])
    return {"rotations": a, "entry": b, "lines": lines, "rounds": len(rounds)}
