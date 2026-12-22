"""Ghost run (5.125): one of your rounds on the minimap, next to a player who won that round's situation.

Like a ghost in a racing game. From every replay on the server, each player's path through each round is kept in a
small index (ghosts/<match id>.json in the cache, built in the background with the heatmaps): map, side, rank,
agent and role, whether his team won, one point per second, where he was at the checkpoints, and his kills.

For one of your rounds, the ghost is a round that was won by a player on the same map and side, in the same role,
at your rank or one rank around it, whose first seconds start closest to yours. So it's the same start, played by
someone whose round went well, and the page shows where the two of you went different ways.

Only positions are used, and the ghost is shown by rank and agent, never by name.
"""
from __future__ import annotations

import json
import math
import os
import threading
from pathlib import Path

from .. import replayfile as rf
from . import heatmaps as hm

VERSION = 1
DIR = "ghosts"
STEP_S = 1.0                 # one point per second
CHECKS = (10, 20, 30, 45, 60)
START_S = 8.0                # how alike two rounds start: the average distance over the first 8 s
MAX_START = 0.12             # in minimap units (the map is 1 wide); further apart is a different start
_lock = threading.Lock()


def _at(path: list, t: float):
    """[t, u, v] at t (the nearest point within one step), or None."""
    best = None
    for p in path:
        if abs(p[0] - t) <= STEP_S and (best is None or abs(p[0] - t) < abs(best[0] - t)):
            best = p
    return best


def index_match(match, data: dict, offsets: dict[int, int], mi, role_of=lambda a: "") -> list[dict]:
    """Every player's every round in this replay, as ghost entries."""
    paths = rf.round_paths(data, match, offsets)
    out = []
    for r in match.rounds:
        ps = paths.get(r.index) or {}
        for pu, seq in ps.items():
            pl = match.players.get(pu)
            if pl is None or not seq:
                continue
            pts, last = [], -1
            for t, x, y in seq:
                b = int(t / STEP_S)
                if b == last:
                    continue
                last = b
                u, v = mi.to_uv(x, y)
                pts.append([round(t, 1), round(u, 4), round(v, 4)])
            if len(pts) < 3:
                continue
            at = {}
            for c in CHECKS:
                q = next((p for p in seq if abs(p[0] - c) <= 0.6), None)
                if q is not None:
                    try:
                        at[str(c)] = mi.area(q[1], q[2])
                    except Exception:                       # noqa: BLE001 (no callouts: no names)
                        pass
            died = next((k.t_round_ms / 1000 for k in r.kills if k.victim == pu), None)
            kills = [[round(k.t_round_ms / 1000, 1)] + [round(z, 4) for z in mi.to_uv(k.victim_x, k.victim_y)]
                     for k in r.kills if k.killer == pu]
            out.append({"m": match.match_id.lower(), "r": r.index, "p": pu, "map": match.map_name,
                        "side": r.side_of(pl.team), "won": int(r.winning_team == pl.team), "tier": hm.rank_group(pl.tier),
                        "agent": pl.agent, "cls": role_of(pl.agent), "path": pts, "at": at, "died": died, "kills": kills,
                        "date": (getattr(match, "started_at", "") or "")[:10]})
    return out


def index_file(cache_dir: Path, match_id: str) -> Path:
    return Path(cache_dir) / DIR / f"{match_id.lower()}.json"


def build(replays_dir: Path, cache_dir: Path, match_id: str, load_match, mi_for, role_of=lambda a: "") -> list | None:
    """The index of one replay (made once, then read); None if the replay doesn't fit its match."""
    f = index_file(cache_dir, match_id)
    try:
        d = json.loads(f.read_text())
        if d.get("v") == VERSION:
            return d["rounds"]
    except (OSError, ValueError):
        pass
    try:
        data = rf.load(Path(replays_dir), match_id)
        m = load_match(Path(cache_dir) / "matches" / f"{match_id}.json")
    except Exception:                                       # noqa: BLE001 (no cached match: try again later)
        return None
    if not data:
        return None
    mi = mi_for(m.map_id, m.map_name)
    if mi is None:
        return None
    offsets, q = rf.align(data, m)
    rounds = index_match(m, data, offsets, mi, role_of) if offsets and q.get("share", 0) >= 0.5 else []
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps({"v": VERSION, "rounds": rounds}, separators=(",", ":")))
    os.replace(tmp, f)
    return rounds


def refresh(replays_dir: Path, cache_dir: Path, load_match, mi_for, role_of=lambda a: "") -> int:
    """Index every replay that has no index yet. Returns how many were made."""
    if not _lock.acquire(blocking=False):
        return 0
    n = 0
    try:
        for mid in rf.stored(Path(replays_dir)):
            if not index_file(cache_dir, mid).exists():
                n += build(replays_dir, cache_dir, mid, load_match, mi_for, role_of) is not None
    finally:
        _lock.release()
    return n


_files: dict[str, tuple] = {}          # 5.128: path -> (mtime_ns, size, rounds): only changed files are read again


def signature(cache_dir: Path) -> list:
    """5.142.0: changes when a replay is added or read again (for pages that keep their numbers)."""
    ts = [f.stat().st_mtime_ns for f in index_file(cache_dir, "x").parent.glob("*.json")]
    return [len(ts), max(ts, default=0)]


def all_rounds(cache_dir: Path) -> list[dict]:
    out = []
    d = Path(cache_dir) / DIR
    seen = set()
    for f in d.glob("*.json") if d.exists() else []:
        key = str(f)
        seen.add(key)
        try:
            st = f.stat()
            have = _files.get(key)
            if have is None or have[:2] != (st.st_mtime_ns, st.st_size):
                rounds = json.loads(f.read_text()).get("rounds") or []
                for g in rounds:
                    g["start"] = starts(g)
                have = _files[key] = (st.st_mtime_ns, st.st_size, rounds)
        except (OSError, ValueError):
            continue
        out += have[2]
    for key in [k for k in _files if k not in seen and k.startswith(str(d))]:
        del _files[key]
    return out


def starts(g: dict) -> list:
    """Where the path is at 0, 1, ... START_S seconds ([u, v] or None): what start_gap compares."""
    out = []
    for i in range(int(START_S / STEP_S) + 1):
        p = _at(g["path"][:i + 3], i * STEP_S)
        out.append((p[1], p[2]) if p else None)
    return out


def start_gap(a: dict, b: dict) -> float:
    """Average distance (minimap units) between two paths over the first START_S seconds."""
    sa, sb = a.get("start") or starts(a), b.get("start") or starts(b)
    ds = [math.hypot(x[0] - y[0], x[1] - y[1]) for x, y in zip(sa, sb) if x and y]
    return sum(ds) / len(ds) if ds else math.inf


def find(mine: dict, pool: list[dict], my_tier: str = "") -> dict | None:
    """The best ghost for this round of yours, or None."""
    ranks = hm.nearby(my_tier or mine.get("tier") or "")
    best, key = None, None
    for g in pool:
        if (g["map"] != mine["map"] or g["side"] != mine["side"] or not g["won"] or g["p"] == mine["p"]
                or (g["tier"] and g["tier"] not in ranks)):
            continue
        gap = start_gap(mine, g)
        if gap > MAX_START:
            continue
        k = (g["cls"] != mine["cls"], g["agent"] != mine["agent"], round(gap, 3), -len(g["kills"]), g["died"] is not None)
        if key is None or k < key:
            best, key = dict(g, gap=gap), k
    return best


def compare(mine: dict, ghost: dict) -> list[dict]:
    """Checkpoint by checkpoint: where you were and where the ghost was."""
    out = []
    for c in CHECKS:
        a, b = mine["at"].get(str(c)), ghost["at"].get(str(c))
        you_dead = mine["died"] is not None and mine["died"] < c
        g_dead = ghost["died"] is not None and ghost["died"] < c
        if not (a or b) and not (you_dead or g_dead):
            continue
        out.append({"t": c, "you": "dead" if you_dead else (a or "–"), "ghost": "dead" if g_dead else (b or "–"),
                    "same": bool(a and b and a == b)})
    return out


def my_rounds(pool: list[dict], puuid: str, limit: int = 60) -> list[dict]:
    """Your rounds in the index, newest match first."""
    mine = [g for g in pool if g["p"] == puuid]
    return sorted(mine, key=lambda g: (g.get("date") or "", g["m"], -g["r"]), reverse=True)[:limit]


# ---------------------------------------------------------------- 5.141.0: your opening routes
MIN_ROUTE = 6                # rounds before a route gets a verdict


def openings(pool: list[dict], puuid: str) -> list[dict]:
    """How your rounds start: where you were after 10 and after 20 seconds, per map and side, with how those rounds
    went. -> [{map, side, rounds, wr, routes: [{a, b, n, won, wr, early, verdict}]}], the most played first. early: you
    were dead within 30 seconds. verdict: "good"/"bad" against your other routes there (MIN_ROUTE rounds each)."""
    groups: dict[tuple, dict] = {}
    for g in pool:
        if g["p"] != puuid or not g["at"].get("10"):
            continue
        a, b = g["at"]["10"], g["at"].get("20")
        early = g.get("died") is not None and g["died"] <= 30
        if not b and not early:
            continue                                     # no position then, and not because you were dead
        r = groups.setdefault((g["map"], g["side"]), {}).setdefault((a, b or ""), [0, 0, 0])
        r[0] += 1
        r[1] += g["won"]
        r[2] += early
    out = []
    for (mp, side), rs in groups.items():
        n, w = sum(r[0] for r in rs.values()), sum(r[1] for r in rs.values())
        routes = []
        for (a, b), (k, won, early) in sorted(rs.items(), key=lambda x: -x[1][0]):
            rest = (w - won) / (n - k) if n > k else None
            v = ""
            if k >= MIN_ROUTE and n - k >= MIN_ROUTE:
                v = "good" if won / k - rest >= 0.2 else "bad" if rest - won / k >= 0.2 else ""
            routes.append({"a": a, "b": b, "n": k, "won": won, "wr": won / k, "early": early, "verdict": v})
        out.append({"map": mp, "side": side, "rounds": n, "wr": w / n, "routes": routes[:6]})
    return sorted(out, key=lambda x: -x["rounds"])


def stale(cache_dir: Path, replays_dir: Path) -> bool:
    """Some replay has no index yet."""
    return any(not index_file(cache_dir, m).exists() for m in rf.stored(Path(replays_dir)))


def built_at(cache_dir: Path) -> float:
    d = Path(cache_dir) / DIR
    return max((f.stat().st_mtime for f in d.glob("*.json")), default=0.0) if d.exists() else 0.0

