"""5.20: your own spots (Practice › Aim on maps › Creator): built in the 3D map of a real map (drill.js "create"
mode): boxes and walls where you want cover, enemies with a role (one who holds, one who peeks, one who strafes, one
who rushes), and where you stand. Then played as a drill (drill.js "custom" mode), with the enemies shooting back if
you like. Kept per player in myspots.json next to the drill runs (in the database: docstore)."""
from __future__ import annotations

import math
import re
import secrets
import time
from pathlib import Path

from .. import docstore

MAX = 50                       # spots per player
MAX_BOTS = 8
MAX_BOXES = 40
ROLES = ("hold", "peek", "strafe", "rush")
ROLE_NAMES = {"hold": "holder", "peek": "peeker", "strafe": "strafer", "rush": "rusher"}
ID = re.compile(r"^[0-9a-f]{10}$")
DRILL_ID = re.compile(r"^c-([0-9a-f]{10})$")
BOX_MIN, BOX_MAX = 0.2, 12.0   # metres, per side


def path(stats_dir: Path) -> Path:
    return Path(stats_dir) / "myspots.json"


def read(stats_dir: Path) -> list[dict]:
    d = docstore.read(path(stats_dir), [])
    return [x for x in d if isinstance(x, dict) and ID.match(str(x.get("id", "")))] if isinstance(d, list) else []


def write(stats_dir: Path, xs: list[dict]) -> None:
    docstore.write(path(stats_dir), xs[-MAX:])


def get(stats_dir: Path, sid: str) -> dict | None:
    return next((x for x in read(stats_dir) if x["id"] == sid), None) if ID.match(sid or "") else None


def _num(v, lo: float, hi: float) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi else None


def _pt(v) -> list[float] | None:
    if not (isinstance(v, list) and len(v) == 3):
        return None
    xs = [_num(x, -1e4, 1e4) for x in v]
    return [round(x, 2) for x in xs] if all(x is not None for x in xs) else None


def _yaw(v) -> float | None:
    y = _num(v, -100, 100)
    return None if y is None else round(math.atan2(math.sin(y), math.cos(y)), 4)


def clean(d, maps: list[str]) -> dict | None:
    """A spot as the editor sends it; None if it isn't one (bad numbers, no enemy, too many things)."""
    if not isinstance(d, dict) or d.get("map") not in maps:
        return None
    stand, yaw = _pt(d.get("stand")), _yaw(d.get("yaw"))
    if stand is None or yaw is None:
        return None
    bots_in, boxes_in = d.get("bots"), d.get("boxes", [])
    if not isinstance(bots_in, list) or not isinstance(boxes_in, list) or not 1 <= len(bots_in) <= MAX_BOTS \
            or len(boxes_in) > MAX_BOXES:
        return None
    bots = []
    for b in bots_in:
        if not isinstance(b, dict) or b.get("role") not in ROLES:
            return None
        p, y = _pt(b.get("p")), _yaw(b.get("yaw", 0))
        if p is None or y is None:
            return None
        bots.append({"p": p, "yaw": y, "role": b["role"], "crouch": b.get("crouch") is True})
    boxes = []
    for b in boxes_in:
        if not isinstance(b, dict):
            return None
        c, s = _pt(b.get("c")), b.get("s")
        if c is None or not (isinstance(s, list) and len(s) == 3):
            return None
        size = [_num(v, BOX_MIN, BOX_MAX) for v in s]
        if any(v is None for v in size):
            return None
        boxes.append({"c": c, "s": [round(v, 2) for v in size]})
    name = " ".join(str(d.get("name") or "").split())[:60] or "My spot"
    return {"map": d["map"], "name": name, "stand": stand, "yaw": yaw, "bots": bots, "boxes": boxes}


def save(stats_dir: Path, x: dict, sid: str = "") -> str:
    """Adds a spot, or saves one over (sid); -> its id."""
    xs = read(stats_dir)
    old = next((i for i, y in enumerate(xs) if y["id"] == sid), None) if sid else None
    if old is not None:
        xs[old] = {**x, "id": sid, "at": int(time.time())}
    else:
        sid = secrets.token_hex(5)
        xs.append({**x, "id": sid, "at": int(time.time())})
    write(stats_dir, xs)
    return sid


def delete(stats_dir: Path, sid: str) -> bool:
    xs = read(stats_dir)
    keep = [x for x in xs if x["id"] != sid]
    if len(keep) == len(xs):
        return False
    write(stats_dir, keep)
    return True


def drill_id(sid: str) -> str:
    return f"c-{sid}"


def summary(x: dict) -> str:
    """"1 holder · 2 peekers · 6 boxes" for the list."""
    roles: dict[str, int] = {}
    for b in x.get("bots", []):
        roles[b["role"]] = roles.get(b["role"], 0) + 1
    parts = [f"{n} {ROLE_NAMES[r]}{'s' if n != 1 else ''}" for r, n in roles.items()]
    if x.get("boxes"):
        parts.append(f"{len(x['boxes'])} box{'es' if len(x['boxes']) != 1 else ''}")
    return " · ".join(parts)
