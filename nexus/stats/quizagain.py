"""5.145.0: questions of the decision quiz you got wrong come back days later.

A wrong answer puts the question in the deck; it's due after STEPS[0] days. Right then: again after the next step, and
after the last one it's learned and leaves. Wrong: back to the first step. The options come in another order each time,
so the right call has to be known, not "B". Kept in the player's quiz.json under "again" (a copy of the question, so it
survives the next quiz) with "learned" as a count."""
from __future__ import annotations

import random
import time
from datetime import date, timedelta

STEPS = (2, 5, 14)
MAX = 60
PER_ROUND = 8


def _uid(created, q: dict) -> str:
    return f"{int(float(created or 0))}-{q.get('id')}"


def _day(now: float | None) -> date:
    return date.fromtimestamp(now or time.time())


def note(data: dict, answers: list[bool], now: float | None = None) -> int:
    """After a quiz: the wrong ones go into the deck. -> how many were added."""
    deck = data.setdefault("again", [])
    have, n = {x["uid"] for x in deck}, 0
    for q, ok in zip(data.get("questions") or [], answers):
        uid = _uid(data.get("created"), q)
        if ok or uid in have or q.get("rating") == "unrealistic":
            continue
        deck.append({"uid": uid, "step": 0, "misses": 1, "due": (_day(now) + timedelta(days=STEPS[0])).isoformat(),
                     "q": {k: v for k, v in q.items() if k != "rating"}})
        n += 1
    data["again"] = deck[-MAX:]
    return n


def due(data: dict, now: float | None = None) -> list[dict]:
    """The questions due today (longest waiting first), as quiz questions with their options in a new order."""
    today = _day(now).isoformat()
    out = []
    for x in sorted((x for x in data.get("again") or [] if x["due"] <= today), key=lambda x: x["due"])[:PER_ROUND]:
        q = dict(x["q"])
        order = list(range(len(q["options"])))
        random.Random(f"{x['uid']}:{x['step']}:{x['misses']}:{today}").shuffle(order)
        out.append({**q, "id": x["uid"], "options": [q["options"][i] for i in order], "best": order.index(q["best"]),
                    "misses": x["misses"], "step": x["step"]})
    return out


def next_day(data: dict) -> str:
    """When the next question comes back ("" with an empty deck)."""
    return min((x["due"] for x in data.get("again") or []), default="")


def answer(data: dict, uid: str, text: str, now: float | None = None) -> dict | None:
    """One repeated question answered (text: the option picked). -> {"ok", "learned", "due"} or None (not in the deck)."""
    deck = data.get("again") or []
    x = next((x for x in deck if x["uid"] == uid), None)
    if x is None:
        return None
    ok = str(text) == x["q"]["options"][x["q"]["best"]]
    if ok and x["step"] + 1 >= len(STEPS):
        deck.remove(x)
        data["learned"] = int(data.get("learned") or 0) + 1
        return {"ok": True, "learned": True, "due": ""}
    x["step"] = x["step"] + 1 if ok else 0
    x["misses"] += 0 if ok else 1
    x["due"] = (_day(now) + timedelta(days=STEPS[x["step"]])).isoformat()
    return {"ok": ok, "learned": False, "due": x["due"]}


def find(data: dict, uid: str) -> dict | None:
    return next((x["q"] for x in data.get("again") or [] if x["uid"] == uid), None)
