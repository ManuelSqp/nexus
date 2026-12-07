"""5.58: your real clutches as drills. From a replay round (stats/replayview.Ctx.round_view): the moment you became the
last one alive of your team against one or more enemies (1vX), where you stood and looked, and where each enemy was.
That becomes one of your own spots (stats/myspots.py, played in drill.js "custom" mode): you stand where you stood,
each enemy where he was, with a role from what he did next (came at you: rushes; close by: peeks; else holds).

situations() works on plain data (paths [[t, x, y, z, yaw], …] in metres, kills [{t, victim, killer}]), so it's
tested without a replay file. The web side keeps what it found per match (data/…/stats/<pid>/clutches.json)."""
from __future__ import annotations

import bisect
import math

from .. import docstore

RUSH_GAIN_M = 3.0          # an enemy who got this much closer in the next RUSH_S rushes you
RUSH_S = 3.0
PEEK_M = 22.0              # closer than this (and not rushing): he peeks you; further: he holds
MAX_X = 5
KEEP_MATCHES = 40


def at(path: list, t: float) -> list | None:
    """[x, y, z, yaw] at time t (between two samples), None outside the path (dead, not there yet)."""
    if not path or t < path[0][0] - 0.5 or t > path[-1][0] + 0.25:
        return None
    ts = [p[0] for p in path]
    k = bisect.bisect_right(ts, t)
    if k <= 0:
        return list(path[0][1:5])
    if k >= len(path):
        return list(path[-1][1:5])
    a, b = path[k - 1], path[k]
    f = 0.0 if b[0] <= a[0] else min(1.0, max(0.0, (t - a[0]) / (b[0] - a[0])))
    dy = b[4] - a[4]
    if dy > math.pi:
        dy -= 2 * math.pi
    if dy < -math.pi:
        dy += 2 * math.pi
    return [a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f, a[3] + (b[3] - a[3]) * f, a[4] + dy * f]


def _face(frm: list, to: list) -> float:
    """The yaw that looks from frm at to (0 = up the minimap, like the 3D maps' camera)."""
    return math.atan2(to[0] - frm[0], -(to[2] - frm[2]))


def situation(rv: dict, players: list[dict], me: int) -> dict | None:
    """The clutch of one round: {t, x (enemies), stand, yaw, enemies: [{i, p, yaw, role, dist}]} or None (you weren't
    the last one alive of your team with enemies left, or the replay doesn't have where everyone was)."""
    ours = {p["i"] for p in players if p.get("ours")}
    theirs = {p["i"] for p in players if not p.get("ours")}
    if me not in ours or not theirs:
        return None
    paths = rv.get("paths") or {}
    paths = {int(k): v for k, v in paths.items()}
    alive_us, alive_them = set(ours), set(theirs)
    for k in sorted(rv.get("kills") or [], key=lambda k: k.get("t", 0)):
        v = k.get("victim")
        alive_us.discard(v)
        alive_them.discard(v)
        if me not in alive_us or not alive_them:
            return None
        if alive_us == {me}:
            t = float(k.get("t") or 0)
            mine = at(paths.get(me), t)
            if mine is None:
                return None
            enemies = []
            for e in sorted(alive_them):
                p = at(paths.get(e), t)
                if p is None:
                    continue
                d0 = math.hypot(p[0] - mine[0], p[2] - mine[2])
                later = at(paths.get(e), t + RUSH_S)
                d1 = math.hypot(later[0] - mine[0], later[2] - mine[2]) if later else d0
                role = "rush" if d0 - d1 >= RUSH_GAIN_M else ("peek" if d0 <= PEEK_M else "hold")
                enemies.append({"i": e, "p": [round(p[0], 2), round(p[1], 2), round(p[2], 2)],
                                "yaw": round(_face(p, mine), 4), "role": role, "dist": round(d0, 1)})
            if not enemies:
                return None
            yaw = mine[3] if mine[3] is not None else _face(mine, enemies[0]["p"])
            return {"t": round(t, 2), "x": len(alive_them), "stand": [round(mine[0], 2), round(mine[1], 2), round(mine[2], 2)],
                    "yaw": round(math.atan2(math.sin(yaw), math.cos(yaw)), 4), "enemies": enemies[:MAX_X]}
    return None


def spot_of(sit: dict, map_name: str, name: str) -> dict:
    """The situation as one of your own spots (myspots.clean's format)."""
    return {"map": map_name, "name": name[:60], "stand": sit["stand"], "yaw": sit["yaw"],
            "bots": [{"p": e["p"], "yaw": e["yaw"], "role": e["role"], "crouch": False} for e in sit["enemies"]],
            "boxes": []}


def name_of(sit: dict, map_name: str, round_n: int, won: bool | None) -> str:
    res = " (won)" if won else " (lost)" if won is False else ""
    return f"Clutch 1v{sit['x']} · {map_name} R{round_n}{res}"


# ---------------------------------------------------------------------------------------------- what was found
def cache_path(stats_dir):
    from pathlib import Path
    return Path(stats_dir) / "clutches.json"


def read_cache(stats_dir) -> dict:
    d = docstore.read(cache_path(stats_dir), {})
    return d if isinstance(d, dict) else {}


def write_cache(stats_dir, d: dict) -> None:
    if len(d) > KEEP_MATCHES:
        for k in sorted(d, key=lambda k: d[k].get("at", 0))[:len(d) - KEEP_MATCHES]:
            d.pop(k)
    docstore.write(cache_path(stats_dir), d)
