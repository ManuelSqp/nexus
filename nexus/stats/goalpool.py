"""5.68: the team's goal pool (Team › Goals). Everyone writes down goals and ambitions on his own (team goals or
personal ones, like "better aim"): nobody else, not even the team owner, sees who wrote what. The pool shows all of
them together as one list without names, the same goal written by several merged into one line with a count.

Kept in data/teams/<tid>/goals.json: [{id, uid, text, kind: team|personal, done, at}]."""
from __future__ import annotations

import re
import unicodedata

KINDS = ("team", "personal")
MAX_TEXT = 140
MAX_PER_USER = 15


def key(text: str) -> str:
    """Goals that say the same thing: lowercase, no accents, punctuation or filler words."""
    s = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    words = [w for w in re.findall(r"[a-z0-9]+", s) if w not in {"a", "an", "the", "to", "my", "our", "be", "get", "i", "we",
                                                                 "want", "more", "and", "ein", "eine", "mein", "unser", "zu"}]
    return " ".join(words)


def clean(text: str) -> str:
    return " ".join((text or "").split())[:MAX_TEXT]


def pool(items: list[dict]) -> dict:
    """{team: [{text, n, done}], personal: [...]} without anyone's name: merged by key(), most written first."""
    out: dict[str, list[dict]] = {k: [] for k in KINDS}
    groups: dict[tuple[str, str], dict] = {}
    for it in items:
        kind = it.get("kind") if it.get("kind") in KINDS else "team"
        k = (kind, key(it.get("text", "")))
        if not k[1]:
            continue
        gr = groups.get(k)
        if gr is None:
            gr = groups[k] = {"text": clean(it["text"]), "n": 0, "done": 0, "uids": set()}
            out[kind].append(gr)
        if it.get("uid") not in gr["uids"]:
            gr["uids"].add(it.get("uid"))
            gr["n"] += 1
            gr["done"] += 1 if it.get("done") else 0
    for kind in KINDS:
        out[kind] = [{"text": g["text"], "n": g["n"], "done": g["done"]} for g in
                     sorted(out[kind], key=lambda g: (-g["n"], g["text"].lower()))]
    return out


def mine(items: list[dict], uid: int) -> list[dict]:
    return [it for it in items if it.get("uid") == uid]
