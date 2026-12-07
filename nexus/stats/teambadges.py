"""5.68: team badges (Team › Records): what the team did together, in levels like the player badges
(stats/badges.py): games and wins together, a win streak together, strats in the book, days everyone practised and
review evenings. Plain data in, the badge list out."""
from __future__ import annotations

TEAM_BADGES = [
    # id, name, what (counted), levels (bronze, silver, gold)
    ("games", "Five stack", "games played together (2+ of you)", (10, 50, 200)),
    ("wins", "Winning together", "games won together", (5, 25, 100)),
    ("streak", "On a run", "wins in a row together (best run)", (3, 5, 8)),
    ("strats", "Playbook", "strats in the strat book", (5, 15, 40)),
    ("practice", "Everyone in", "days everyone practised", (3, 10, 30)),
    ("evenings", "Review nights", "review evenings held", (2, 8, 20)),
]
LEVELS = ["bronze", "silver", "gold"]


def badges(counts: dict) -> list[dict]:
    """[{id, name, what, count, level (0-3), level_name, next (the count for the next level or None), pct}]"""
    out = []
    for bid, name, what, steps in TEAM_BADGES:
        n = int(counts.get(bid) or 0)
        lvl = sum(1 for s in steps if n >= s)
        nxt = steps[lvl] if lvl < len(steps) else None
        prev = steps[lvl - 1] if lvl else 0
        pct = 100 if nxt is None else round(100 * (n - prev) / max(1, nxt - prev))
        out.append({"id": bid, "name": name, "what": what, "count": n, "level": lvl,
                    "level_name": LEVELS[lvl - 1] if lvl else "", "next": nxt, "pct": max(0, min(100, pct))})
    return out


def together(rows_by_pid: dict[int, list[dict]], min_players: int = 3) -> list[dict]:
    """The games 3+ of the players played together, oldest first: [{match_id, started_at, won}]."""
    seen: dict[str, dict] = {}
    count: dict[str, int] = {}
    for rows in rows_by_pid.values():
        for r in rows:
            mid = r.get("match_id")
            if mid:
                count[mid] = count.get(mid, 0) + 1
                seen.setdefault(mid, r)
    out = [{"match_id": m, "started_at": str(seen[m].get("started_at") or ""), "won": bool(seen[m].get("won"))}
           for m, n in count.items() if n >= min_players]
    return sorted(out, key=lambda x: x["started_at"])


def best_run(games: list[dict]) -> int:
    best = run = 0
    for gm in games:
        run = run + 1 if gm["won"] else 0
        best = max(best, run)
    return best


def all_practised(days_by_pid: dict[int, dict]) -> int:
    """Days on which every player practised (players with no practice at all don't block it)."""
    sets = [set(d) for d in days_by_pid.values() if d]
    if len(sets) < 2:
        return 0
    return len(set.intersection(*sets))
