"""4.99: badges and milestones, worked out from what's already there (nothing to tick): practice days in a row,
aim trainer rounds, drill sessions on the maps, walking the maps, lineups saved, goals reached, games played, review
evenings with the team. Each badge has levels (bronze, silver, gold); the page shows what's next and how far."""
from __future__ import annotations

LEVELS = ("bronze", "silver", "gold")
BADGES = [
    # id, name, what, the levels' numbers
    ("streak", "Every day", "days in a row with practice (best run)", (7, 30, 100)),
    ("practice", "Regular", "days with practice", (20, 100, 365)),
    ("trainer", "Aim trainer", "aim trainer rounds", (100, 1000, 5000)),
    ("drills", "On the map", "drill sessions on the 3D maps", (20, 100, 500)),
    ("walk", "Knows the map", "maps walked (Walk the map) with every callout found", (1, 5, 10)),
    ("lineups", "Lineups", "lineups saved", (5, 25, 100)),
    ("goals", "Goal getter", "goals reached", (1, 5, 20)),
    ("games", "Grinder", "games in Nexus", (50, 250, 1000)),
    ("evenings", "Reviewer", "review evenings with the team", (3, 15, 50)),
]


def badges(counts: dict) -> list[dict]:
    """counts: badge id -> number. -> [{id, name, what, n, level (None/bronze/silver/gold), next, to_next, pct}]"""
    out = []
    for bid, name, what, steps in BADGES:
        n = int(counts.get(bid) or 0)
        got = [lv for lv, need in zip(LEVELS, steps) if n >= need]
        level = got[-1] if got else None
        nxt = next((need for need in steps if n < need), None)
        prev = steps[len(got) - 1] if got else 0
        out.append({"id": bid, "name": name, "what": what, "n": n, "level": level, "next": nxt,
                    "to_next": (nxt - n) if nxt else 0,
                    "pct": 100 if nxt is None else round(100 * (n - prev) / (nxt - prev)) if nxt > prev else 0})
    return out


def walked(drill_runs: dict) -> int:
    """Maps walked with every callout found in one session (Walk the map: w-… drill ids)."""
    n = 0
    for did, runs in (drill_runs or {}).items():
        if not str(did).startswith("w-"):
            continue
        if any((r.get("reps") or []) and all(isinstance(x, (int, float)) for x in r["reps"]) and len(r["reps"]) >= 5
               for r in runs or []):
            n += 1
    return n


def new_ones(before: dict, now: list[dict]) -> list[dict]:
    """The badges that went up a level since `before` ({id: level})."""
    order = {None: -1, **{lv: i for i, lv in enumerate(LEVELS)}}
    return [b for b in now if order[b["level"]] > order[before.get(b["id"])]]
