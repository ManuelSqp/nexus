"""5.68: shared notes per opponent (Premier › an opponent's page): anyone in the team writes what he noticed about
them, and anyone answers under it (a thread). Kept in data/teams/<tid>/opponent_notes.json:
{premier team id: [{id, uid, by, text, at, replies: [{id, uid, by, text, at}]}]}."""
from __future__ import annotations

import re

MAX_TEXT = 1000
MAX_NOTES = 200
TEAM_ID = re.compile(r"^[A-Za-z0-9-]{1,64}$")


def add(notes: list[dict], nid: str, uid: int, by: str, text: str, at: float, parent: str | None = None) -> bool:
    text = (text or "").strip()[:MAX_TEXT]
    if not text:
        return False
    item = {"id": nid, "uid": uid, "by": by, "text": text, "at": at}
    if parent:
        p = next((n for n in notes if n["id"] == parent), None)
        if p is None:
            return False
        p.setdefault("replies", []).append(item)
        return True
    if len(notes) >= MAX_NOTES:
        return False
    notes.insert(0, {**item, "replies": []})
    return True


def remove(notes: list[dict], nid: str, uid: int, owner: bool) -> bool:
    """Your own note or reply (the team owner: any). A note goes with its replies."""
    for i, n in enumerate(notes):
        if n["id"] == nid and (owner or n["uid"] == uid):
            notes.pop(i)
            return True
        for j, r in enumerate(n.get("replies") or []):
            if r["id"] == nid and (owner or r["uid"] == uid):
                n["replies"].pop(j)
                return True
    return False
