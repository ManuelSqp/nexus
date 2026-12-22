"""5.156.0: several conversations with the coach per player, each about its own topic.

One file per user and player (stats/ask-u<uid>.json): {"chats": [{"id", "title", "folder", "t", "items": [...]}]}. Until 5.155 the
file held a single conversation ({"items": [...]}); it's read as a chat of its own, so nothing is lost."""
from __future__ import annotations

import json
import secrets
import time
from pathlib import Path

from .. import atomic
from .drafts import retire

MAX_ITEMS = 60                 # questions kept per chat
MAX_CHATS = 100                # then the oldest without a folder goes
TITLE, FOLDER = 60, 30


def _line(s, n: int) -> str:
    return " ".join(str(s or "").split())[:n].strip()


def title_of(question: str) -> str:
    """The first question as a title, cut at a word."""
    q = _line(question, 400)
    if len(q) <= 48:
        return q
    return q[:48].rsplit(" ", 1)[0].rstrip(",.;:-") + " …"


class Chats:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> list[dict]:
        try:
            d = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return []
        if isinstance(d, dict) and isinstance(d.get("chats"), list):
            return d["chats"]
        items = d.get("items") if isinstance(d, dict) else None
        if not items:
            return []
        return [{"id": "first", "title": title_of(items[0].get("q", "")), "folder": "", "t": items[-1].get("t") or 0, "items": items}]

    def save(self, chats: list[dict]) -> None:
        chats = sorted(chats, key=lambda c: -(c.get("t") or 0))
        while len(chats) > MAX_CHATS:
            old = next((c for c in reversed(chats) if not c.get("folder")), chats[-1])
            chats.remove(old)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_json(self.path, {"chats": chats}, ensure_ascii=False)

    def get(self, cid: str) -> dict | None:
        return next((c for c in self.load() if c["id"] == cid), None)

    def start(self, question: str, now: float | None = None) -> str:
        """A new chat, named after its first question. -> its id"""
        cid = secrets.token_hex(5)
        self.save([{"id": cid, "title": title_of(question), "folder": "", "t": now or time.time(), "items": []}, *self.load()])
        return cid

    def add(self, cid: str, item: dict) -> bool:
        """A question and its answer. False: the chat was deleted meanwhile."""
        chats = self.load()
        c = next((c for c in chats if c["id"] == cid), None)
        if c is None:
            return False
        retire(c["items"], item.get("drafts") or [])
        c["items"] = [*c["items"], item][-MAX_ITEMS:]
        c["t"] = item["t"]
        self.save(chats)
        return True

    def draft(self, cid: str, did: str) -> dict | None:
        """5.158.0: one draft of this chat."""
        return next((d for it in (self.get(cid) or {}).get("items", []) for d in it.get("drafts") or [] if d["id"] == did), None)

    def mark_draft(self, cid: str, did: str, status: str, url: str = "") -> dict | None:
        chats = self.load()
        for c in chats:
            for it in c["items"] if c["id"] == cid else []:
                for d in it.get("drafts") or []:
                    if d["id"] == did:
                        d.update(status=status, url=url)
                        self.save(chats)
                        return d
        return None

    def change(self, cid: str, title: str | None = None, folder: str | None = None) -> bool:
        chats = self.load()
        c = next((c for c in chats if c["id"] == cid), None)
        if c is None:
            return False
        if title is not None and _line(title, TITLE):
            c["title"] = _line(title, TITLE)
        if folder is not None:
            f = _line(folder, FOLDER)                    # "aim" goes into the folder "Aim" that's already there
            c["folder"] = next((x["folder"] for x in chats if x.get("folder", "").lower() == f.lower()), f) if f else ""
        self.save(chats)
        return True

    def delete(self, cid: str) -> bool:
        chats = self.load()
        left = [c for c in chats if c["id"] != cid]
        self.save(left)
        return len(left) < len(chats)


def groups(chats: list[dict], now: float | None = None) -> list[dict]:
    """[{"name", "folder": bool, "chats"}]: the folders by name, then the rest by when they were last used."""
    now = now or time.time()
    midnight = time.mktime((*time.localtime(now)[:3], 0, 0, 0, 0, 0, -1))
    chats = sorted(chats, key=lambda c: -(c.get("t") or 0))
    out = [{"name": f, "folder": True, "chats": [c for c in chats if c.get("folder") == f]}
           for f in sorted({c["folder"] for c in chats if c.get("folder")}, key=str.lower)]
    rest = [c for c in chats if not c.get("folder")]
    for name, a, b in (("Today", midnight, float("inf")), ("Last 7 days", midnight - 7 * 86400, midnight), ("Older", float("-inf"), midnight - 7 * 86400)):
        xs = [c for c in rest if a <= (c.get("t") or 0) < b]
        if xs:
            out.append({"name": name, "folder": False, "chats": xs})
    return out
