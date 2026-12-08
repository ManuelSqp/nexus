"""5.88: the team's call library (Team › Calls): short mid-round calls everyone says the same way, with what they
mean. Starts with common ones; the team adds its own. The page reads a call out (the browser's voice) so everyone
hears how it's said. Plain data."""
from __future__ import annotations

import secrets

STARTERS = [
    ("Rotate", "Leave this site now, go to the other one.", ""),
    ("Hold", "Stay where you are, don't peek, wait for the call.", ""),
    ("Fall back", "Give up the space, play retake.", ""),
    ("Stack A", "Everyone on A this round.", ""),
    ("Stack B", "Everyone on B this round.", ""),
    ("Lurk", "One player stays back to cut the rotation.", ""),
    ("Trade me", "I'm peeking: be right behind me.", ""),
    ("One shot", "The enemy you hit is almost dead (one more bullet).", ""),
    ("Last one", "One enemy left: play time and crossfire, no solo peeks.", ""),
    ("Play post-plant", "Spike is down: hide, hold the spike, don't push.", ""),
    ("Save", "Don't fight: keep your gun for next round.", ""),
    ("Default", "Spread out and take map control, no site yet.", ""),
]
MAX = 80


def starters() -> list[dict]:
    return [{"id": f"s{i}", "text": t, "means": m, "map": mp, "starter": True} for i, (t, m, mp) in enumerate(STARTERS)]


def add(items: list[dict], text: str, means: str, map_name: str, uid: int) -> dict | None:
    text = " ".join((text or "").split())[:40]
    if not text or len(items) >= MAX:
        return None
    it = {"id": secrets.token_hex(4), "text": text, "means": " ".join((means or "").split())[:200],
          "map": (map_name or "")[:20], "uid": uid}
    items.append(it)
    return it


def view(items: list[dict], hidden: list[str], map_name: str = "") -> list[dict]:
    """The team's calls then the starters it hasn't hidden; with a map: that map's and the general ones."""
    out = [dict(x, starter=False) for x in items] + [s for s in starters() if s["id"] not in hidden]
    return [x for x in out if not map_name or not x["map"] or x["map"] == map_name]
