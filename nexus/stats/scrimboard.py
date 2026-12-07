"""5.71: the scrim finder (Team › Scrims › Find a scrim): teams on this Nexus server post when they want a scrim
(day, time, maps, a line), other teams ask for it, the poster accepts one, and the scrim goes into both teams'
events (Availability, the calendar). Kept in data/scrimboard.json: {"posts": [...]}."""
from __future__ import annotations

import re
from datetime import date

MAX_POSTS = 200
MAX_OPEN_PER_TEAM = 5
NOTE_MAX = 200
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def clean(f, maps_known: list[str], today: date) -> dict | None:
    try:
        d = date.fromisoformat(str(f.get("date") or ""))
    except ValueError:
        return None
    tm = str(f.get("time") or "")
    if d < today or (d - today).days > 60 or not TIME.match(tm):
        return None
    maps = [m for m in (f.getlist("maps") if hasattr(f, "getlist") else f.get("maps") or []) if m in maps_known][:7]
    return {"date": d.isoformat(), "time": tm, "maps": maps, "note": str(f.get("note") or "").strip()[:NOTE_MAX]}


def open_posts(posts: list[dict], today: date) -> list[dict]:
    return sorted((p for p in posts if p["date"] >= today.isoformat() and not p.get("with")),
                  key=lambda p: (p["date"], p["time"]))


def prune(posts: list[dict], today: date) -> list[dict]:
    keep = [p for p in posts if p["date"] >= (today.replace(day=1) if today.day > 7 else today).isoformat()]
    return keep[-MAX_POSTS:]


def ask(post: dict, tid: int, team: str, uid: int, msg: str) -> bool:
    if post["tid"] == tid or post.get("with") or any(a["tid"] == tid for a in post.get("asks") or []):
        return False
    post.setdefault("asks", []).append({"tid": tid, "team": team, "by": uid, "msg": (msg or "").strip()[:NOTE_MAX]})
    return True


def accept(post: dict, tid: int) -> dict | None:
    a = next((x for x in post.get("asks") or [] if x["tid"] == tid), None)
    if a is None or post.get("with"):
        return None
    post["with"] = {"tid": a["tid"], "team": a["team"]}
    return a
