"""Aim and movement in the fights of a match, from VALORANT's replay file (replayfile.py keeps every player's
position and horizontal view ten times a second, and the server's own deaths).

A fight is every death between two players of different teams; both of them are measured:
    still    share of their fights in which they stood still: moved under STILL_MPS in the WINDOW_MS before the
             fight ended (moving shots go wide, the idea behind counter-strafing)
    preaim   median horizontal angle between where they looked and where the opponent stood, PRE_MS before the
             fight ended (how far they had to turn: crosshair placement, left and right only)
    facing   share of their fights with that angle under FACING_DEG
With fewer than MIN_FIGHTS fights a player's numbers are None. The file has no up/down view, no shots and no moment
an enemy came into view, so there is no reaction time or head-level aim here.

Each match's numbers are kept next to its replay (<match id>.duels.json, every player with the rank shown in the
match), so a replay is read once; skills.py grades yours against players of your rank in the other replays."""
from __future__ import annotations

import bisect
import json
import math
import statistics
from pathlib import Path

from .. import atomic, replayfile
from ..models import Match
from .rank import tier_id

STILL_MPS = 1.5
WINDOW_MS = 250
PRE_MS = 500
FACING_DEG = 20
MIN_FIGHTS = 4
MAX_GAP_MS = 300          # a position older than this at the asked time doesn't count
VERSION = 1


def _angle(a: list, b: list) -> float:
    """Horizontal degrees between a's view (world yaw, deg) and the direction from a to b (world x, y)."""
    to = math.degrees(math.atan2(b[2] - a[2], b[1] - a[1]))
    return abs((to - a[4] + 180) % 360 - 180)


def duels(data: dict, match: Match) -> dict[str, dict]:
    """Per player of the match (puuid): rank id, fights, still %, pre-aim angle (median deg), facing %."""
    who = {p.lower(): p for p in match.players}
    pos = {who[s]: rows for s, rows in (data.get("pos") or {}).items() if s in who and rows}
    times = {p: [r[0] for r in rows] for p, rows in pos.items()}

    def at(p, t):
        ts = times.get(p)
        i = bisect.bisect_right(ts, t) - 1 if ts else -1
        return pos[p][i] if i >= 0 and t - ts[i] <= MAX_GAP_MS else None

    acc: dict[str, list] = {p: [0, 0, []] for p in match.players}         # [still, measured, angles]
    for t, k, v in data.get("deaths") or []:
        k, v = who.get(str(k).lower()), who.get(str(v).lower())
        if not k or not v or k == v or match.players[k].team == match.players[v].team:
            continue
        for me, opp in ((k, v), (v, k)):
            now, before = at(me, t), at(me, t - WINDOW_MS)
            if now is not None and before is not None and now[0] > before[0]:
                mps = math.hypot(now[1] - before[1], now[2] - before[2]) / 100 / ((now[0] - before[0]) / 1000)
                acc[me][0] += mps < STILL_MPS
                acc[me][1] += 1
            a, b = at(me, t - PRE_MS), at(opp, t - PRE_MS)
            if a is not None and b is not None and len(a) > 4:
                acc[me][2].append(_angle(a, b))
    out = {}
    for p, (still, n, angles) in acc.items():
        ok, ok_a = n >= MIN_FIGHTS, len(angles) >= MIN_FIGHTS
        out[p] = {"tier": tier_id(match.players[p].tier), "fights": max(n, len(angles)),
                  "still": round(100 * still / n, 1) if ok else None,
                  "preaim": round(statistics.median(angles), 1) if ok_a else None,
                  "facing": round(100 * sum(x < FACING_DEG for x in angles) / len(angles), 1) if ok_a else None}
    return out


def _file(replays_dir: Path, match_id: str) -> Path:
    return Path(replays_dir) / f"{match_id.lower()}.duels.json"


def cached(replays_dir: Path, match_id: str, match: Match | None = None) -> dict | None:
    """This match's numbers per player: from the file next to the replay, else measured from the replay (when there
    is one and the match is given) and kept. None without a replay."""
    if not replayfile.ID_RE.fullmatch(str(match_id).lower()):
        return None
    f = _file(replays_dir, match_id)
    try:
        d = json.loads(f.read_text())
        if d.get("v") == VERSION:
            return d["players"]
    except (OSError, ValueError, KeyError):
        pass
    if match is None or not replayfile.has_replay(Path(replays_dir), match_id.lower()):
        return None
    data = replayfile.load(Path(replays_dir), match_id.lower())
    if data is None:
        return None
    players = duels(data, match)
    atomic.write_json(f, {"v": VERSION, "match_id": match_id.lower(), "players": players})
    return players


def pool(replays_dir: Path, exclude: str = "") -> list[dict]:
    """Every player of every measured replay but one match's: [{tier, still, preaim, facing, …}, …]."""
    out = []
    for f in sorted(Path(replays_dir).glob("*.duels.json")):
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if d.get("v") == VERSION and d.get("match_id") != exclude.lower():
            out.extend({**p, "match": d.get("match_id")} for p in (d.get("players") or {}).values()
                       if p.get("tier") is not None)
    return out
