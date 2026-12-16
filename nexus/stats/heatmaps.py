"""Where winners stand (5.118): heatmaps from every replay on the server, by map, side, moment and rank.

Every replay has all ten players' positions, so the server's replays hold the positions of many players at your
rank and around it. For each round of each replay (aligned to the match data, replayfile.align) and each player:
where they stood SLOTS seconds into the round, counted on a GRID x GRID raster of the minimap, split by whether
their team won that round. So you see, for a map, a side and a moment, where the players of the winning rounds
were against the losing ones, at your rank, and where you usually are then.

Learned in the background into data/cache/heatmaps.json (new replays only, at most once a day).
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

GRID = 40
SLOTS = (10, 20, 30, 45, 60)
FILE = "heatmaps.json"
VERSION = 1
REBUILD_S = 24 * 3600
RANKS = ("Iron", "Bronze", "Silver", "Gold", "Platinum", "Diamond", "Ascendant", "Immortal", "Radiant")
_lock = threading.Lock()


def rank_group(tier: str) -> str:
    """"Diamond 2" -> "Diamond"; unranked -> ""."""
    w = (tier or "").split(" ")[0]
    return w if w in RANKS else ""


def nearby(group: str) -> set[str]:
    """Your rank and the one on each side (the lobbies you play in)."""
    if group not in RANKS:
        return set(RANKS)
    i = RANKS.index(group)
    return set(RANKS[max(0, i - 1): i + 2])


def _at(path: list, t: float):
    """The position at t seconds into the round (within a second), or None (dead or unknown)."""
    best = None
    for p in path:
        if abs(p[0] - t) <= 1.0 and (best is None or abs(p[0] - t) < abs(best[0] - t)):
            best = p
    return best


def cell(u: float, v: float) -> int | None:
    if not (0 <= u < 1 and 0 <= v < 1):
        return None
    return int(v * GRID) * GRID + int(u * GRID)


def add_match(acc: dict, match, paths_by_round: dict[int, dict[str, list]], uv) -> None:
    """Count one replay's rounds into acc: key "map|side|slot|won|rank" -> {cell: n}; also "...|subject" lists."""
    for rnd in match.rounds:
        paths = paths_by_round.get(rnd.index) or {}
        for pu, path in paths.items():
            pl = match.players.get(pu)
            if pl is None or not path:
                continue
            side = rnd.side_of(pl.team)
            won = "w" if rnd.winning_team == pl.team else "l"
            rg = rank_group(pl.tier)
            for s in SLOTS:
                p = _at(path, s)
                if p is None:
                    continue
                c = cell(*uv(p[1], p[2]))
                if c is None:
                    continue
                k = f"{match.map_name}|{side}|{s}|{won}|{rg}"
                g = acc.setdefault(k, {})
                g[str(c)] = g.get(str(c), 0) + 1
                mine = acc.setdefault(f"me|{pu}|{match.map_name}|{side}|{s}", {})
                mine[str(c)] = mine.get(str(c), 0) + 1


def learn(replays_dir: Path, cache_dir: Path, load_match, uv_for, have: dict | None = None) -> dict:
    """Count the replays not counted yet. uv_for(map_id, name) -> (x, y) -> (u, v) or None."""
    from .. import replayfile as rf
    t = have if have and have.get("v") == VERSION else {"v": VERSION, "grid": GRID, "counts": {}, "ids": []}
    seen = set(t["ids"])
    for mid in rf.stored(Path(replays_dir)):
        if mid in seen:
            continue
        seen.add(mid)
        try:
            data = rf.load(Path(replays_dir), mid)
            m = load_match(Path(cache_dir) / "matches" / f"{mid}.json")
        except Exception:                              # noqa: BLE001 (no cached match or a broken file: skip)
            continue
        if not data:
            continue
        uv = uv_for(m.map_id, m.map_name)
        if uv is None:
            continue
        offsets, q = rf.align(data, m)
        if q.get("share", 0) < 0.5:
            continue                                    # the replay doesn't line up with the match well enough
        add_match(t["counts"], m, rf.round_paths(data, m, offsets), uv)
    t["ids"] = sorted(seen)
    t["at"] = time.time()
    return t


def path(cache_dir: Path) -> Path:
    return Path(cache_dir) / FILE


def load(cache_dir: Path) -> dict | None:
    try:
        return json.loads(path(cache_dir).read_text())
    except (OSError, ValueError):
        return None


def refresh(replays_dir: Path, cache_dir: Path, load_match, uv_for, force: bool = False) -> dict | None:
    if not _lock.acquire(blocking=False):
        return None
    try:
        cur = load(cache_dir)
        if cur and not force and time.time() - cur.get("at", 0) < REBUILD_S:
            return cur
        t = learn(replays_dir, cache_dir, load_match, uv_for, cur)
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        tmp = path(cache_dir).with_suffix(".tmp")
        tmp.write_text(json.dumps(t))
        os.replace(tmp, path(cache_dir))
        return t
    finally:
        _lock.release()


def view(t: dict | None, map_name: str, side: str, slot: int, ranks: set[str], me: str = "") -> dict:
    """The two heatmaps (won, lost) and yours for one map, side and moment: cells as [u, v, size, share 0..1]."""
    counts = (t or {}).get("counts") or {}

    def merged(won: str) -> dict[int, int]:
        out: dict[int, int] = {}
        for k, g in counts.items():
            parts = k.split("|")
            if parts[0] == "me" or parts[:4] != [map_name, side, str(slot), won] or parts[4] not in ranks:
                continue
            for c, n in g.items():
                out[int(c)] = out.get(int(c), 0) + n
        return out

    def cells(g: dict[int, int]) -> tuple[list, int]:
        top = max(g.values(), default=0)
        tot = sum(g.values())
        return [[(c % GRID) / GRID, (c // GRID) / GRID, 1 / GRID, round(n / top, 3)] for c, n in g.items()] if top else [], tot
    w, nw = cells(merged("w"))
    lo, nl = cells(merged("l"))
    mine, nm = cells({int(c): n for c, n in (counts.get(f"me|{me}|{map_name}|{side}|{slot}") or {}).items()}) if me else ([], 0)
    maps = sorted({k.split("|")[0] for k in counts if not k.startswith("me|")})
    return {"won": w, "lost": lo, "mine": mine, "n_won": nw, "n_lost": nl, "n_mine": nm, "maps": maps,
            "replays": len((t or {}).get("ids") or [])}
