"""Profile badges: short labels for how someone plays, worked out from their recent ranked games (like OP.GG's).

Each badge compares one number with the other players in the same matches (the `peers` of each game row, players
with a known rank), as a percentile. Levels: I from the 65th percentile, II from the 80th, III from the 92nd.
Without enough peers, typical ranked numbers are the reference (style.REFERENCE). Every badge says its number, so
a hover shows what it rests on. Fall Guy (many deaths) is a weakness and is marked as one; Survivor is its
opposite, so a player gets at most one of the two.

Peer columns (games.peer_metrics): rank id, ACS, kills, deaths, assists (per round), ADR, ..."""
from __future__ import annotations

import math
from collections import Counter

from . import roles
from .aggregate import filter_rows
from .style import REFERENCE

WINDOW = 20                 # the newest ranked games
MIN_GAMES = 5
MIN_PEERS = 30              # peer player-games needed for a percentile against your lobbies
LEVELS = ((0.92, 3), (0.80, 2), (0.65, 1))
ROMAN = {1: "I", 2: "II", 3: "III"}
ROLE_SHARE = 0.40           # a role badge from 40 % of the games on that role
TOP_SHARE = ((0.50, 3), (0.35, 2), (0.25, 1))   # top of the scoreboard in this share of games (1 in 10 by chance)
REF = {**REFERENCE, "adr": (135.0, 25.0)}
PEER_COL = {"kpr": 2, "dpr": 3, "apr": 4, "adr": 5}

# id, name, the number, higher is better?, text (with the number)
STATS = [
    ("executioner", "Executioner", "kpr", True, "High kills per round. Average: {v:.2f}"),
    ("destroyer", "Destroyer", "adr", True, "High damage per round. Average: {v:.1f}"),
    ("collaborator", "Collaborator", "apr", True, "High assists per round. Average: {v:.2f}"),
    ("survivor", "Survivor", "dpr", False, "Dies rarely. Deaths per round: {v:.2f}"),
    ("fall_guy", "Fall Guy", "dpr", None, "High deaths per round. Average: {v:.2f}"),
]


def _pct(value: float, population: list[float]) -> float:
    below = sum(1 for x in population if x < value)
    equal = sum(1 for x in population if x == value)
    return (below + 0.5 * equal) / len(population)


def _norm(value: float, key: str) -> float:
    mu, sd = REF[key]
    return 0.5 * (1 + math.erf((value - mu) / (sd * math.sqrt(2))))


def _level(p: float, steps=LEVELS) -> int | None:
    return next((lv for need, lv in steps if p >= need), None)


def numbers(rows: list[dict]) -> dict:
    """Per-round averages over the games (weighted by rounds)."""
    rounds = sum(r["rounds"] for r in rows) or 1
    return {"kpr": sum(r["kills"] for r in rows) / rounds, "dpr": sum(r["deaths"] for r in rows) / rounds,
            "apr": sum(r["assists"] for r in rows) / rounds,
            "adr": sum(r.get("adr", 0) * r["rounds"] for r in rows) / rounds}


def badges(rows: list[dict]) -> list[dict]:
    """rows: game rows, newest first. -> [{id, name, level, roman, text, good}] (empty below MIN_GAMES)."""
    games = filter_rows(rows)[:WINDOW]
    if len(games) < MIN_GAMES:
        return []
    out = []
    top = sum(1 for r in games if r.get("peers") and r.get("acs", 0) > max((p[1] or 0) for p in r["peers"]))
    with_peers = sum(1 for r in games if r.get("peers"))
    if with_peers >= MIN_GAMES and (lv := _level(top / with_peers, TOP_SHARE)):
        out.append({"id": "top", "name": "Legendary Agent", "level": lv, "roman": ROMAN[lv], "good": True,
                    "text": f"Finishes first on the scoreboard in {top} of {with_peers} games."})
    role, n = Counter(roles.role_of(r["agent"]) for r in games).most_common(1)[0]
    if role and role != "?" and n / len(games) >= ROLE_SHARE:
        out.append({"id": f"role_{role.lower()}", "name": role, "level": None, "roman": "", "good": True,
                    "text": f"Prefers the {role} role: {round(100 * n / len(games))} % of games."})
    nums = numbers(games)
    peers = [p for r in games for p in (r.get("peers") or [])]
    for bid, name, key, higher, text in STATS:
        pop = [p[PEER_COL[key]] for p in peers if p[PEER_COL[key]] is not None]
        p = _pct(nums[key], pop) if len(pop) >= MIN_PEERS else _norm(nums[key], key)
        lv = _level(p if higher in (True, None) else 1 - p)
        if lv:
            out.append({"id": bid, "name": name, "level": lv, "roman": ROMAN[lv], "good": higher is not None,
                        "text": text.format(v=nums[key])})
    return out
