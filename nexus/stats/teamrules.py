"""5.150.0: the team's rulebook: what you agreed on, one line each, and who has said yes to it.

Anyone suggests a rule; the owner or a manager takes it in (or not). Everybody ticks "agreed", so nobody can say he
didn't know; a rule that changes needs a new tick. Rules marked for the coach go into every report of the team next to
the playbook (coach/engine.py: rules_block). Stored in data/teams/<tid>/rules.json, next to playbook.yaml."""
from __future__ import annotations

import secrets
import time

CATS = {"comms": "Comms", "rounds": "In the round", "money": "Money", "practice": "Practice and matches", "together": "How we treat each other"}
COACHABLE = ("rounds", "money")                       # only what the match data shows (it has no comms)
MAX = 60
MAX_LEN = 200
EXAMPLES = [("comms", "In a clutch only the last player alive talks, unless he asks."),
            ("comms", "Say where, how many and how much damage. No more words until the fight is over."),
            ("rounds", "Nobody peeks alone when we're a player up."),
            ("rounds", "After the plant nobody chases: we hold the spike."),
            ("money", "We buy together: the caller says buy, half buy or save before the round starts."),
            ("money", "Whoever has more than 5,000 credits drops for a teammate."),
            ("practice", "Whoever can't come says so by 18:00 on that day."),
            ("together", "No blaming during a match. We talk about mistakes in the review.")]


def clean(text) -> str:
    return " ".join(str(text or "").split())[:MAX_LEN]


def new(cat: str, text: str, by: str, uid: int, accepted: bool, now: float | None = None) -> dict | None:
    text = clean(text)
    if cat not in CATS or not text:
        return None
    return {"id": secrets.token_hex(4), "cat": cat, "text": text, "by": by, "uid": uid, "at": now or time.time(),
            "in": bool(accepted), "coach": False, "ok": [uid]}


def change(rule: dict, text: str, uid: int, now: float | None = None) -> bool:
    """Another wording: everyone has to agree again. -> did it change"""
    text = clean(text)
    if not text or text == rule["text"]:
        return False
    rule.update(text=text, changed=now or time.time(), ok=[uid])
    return True


def view(rules: list[dict], uid: int, names: dict[int, str]) -> dict:
    """{"groups": [(category label, [rule ...])], "suggested": [...], "todo": rules you haven't agreed to yet}."""
    def one(r: dict) -> dict:
        yes = [u for u in r.get("ok") or [] if u in names]
        return {**r, "mine": uid in yes, "yes": sorted(names[u] for u in yes), "missing": sorted(n for u, n in names.items() if u not in yes),
                "coachable": r["cat"] in COACHABLE}
    vs = [one(r) for r in rules]
    groups = [(label, [r for r in vs if r["in"] and r["cat"] == c]) for c, label in CATS.items()]
    return {"groups": [g for g in groups if g[1]], "suggested": [r for r in vs if not r["in"]],
            "todo": sum(r["in"] and not r["mine"] for r in vs) if uid in names else 0, "n": sum(r["in"] for r in vs)}
