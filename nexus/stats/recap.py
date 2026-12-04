"""5.14: numbers for the player card and the season recap, from a player's stored games (stats/games.py rows)."""
from __future__ import annotations

from collections import Counter


def _avg(xs) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def player(rows: list[dict], since: str = "", until: str = "") -> dict:
    """Agents, maps, form and how he changed over `rows` (newest first), within [since, until) by start date."""
    rs = [r for r in rows if (not since or (r.get("started_at") or "") >= since) and (not until or (r.get("started_at") or "") < until)]
    if not rs:
        return {"games": 0}
    agents = Counter(r.get("agent") for r in rs if r.get("agent"))
    maps: dict[str, list[float]] = {}
    for r in rs:
        maps.setdefault(r.get("map") or "?", []).append(float(r.get("won") or 0))
    best_map = max(((m, sum(w) / len(w), len(w)) for m, w in maps.items() if len(w) >= 2), key=lambda x: (x[1], x[2]),
                   default=None)
    k, d = sum(int(r.get("kills") or 0) for r in rs), sum(int(r.get("deaths") or 0) for r in rs)
    half = len(rs) // 2
    newer, older = rs[:half], rs[half:]
    acs_new, acs_old = _avg(r.get("acs") for r in newer), _avg(r.get("acs") for r in older)
    return {
        "games": len(rs), "wins": sum(1 for r in rs if (r.get("won") or 0) >= 1),
        "agent": agents.most_common(1)[0][0] if agents else "", "agents": agents.most_common(4),
        "roles": Counter(r.get("role") for r in rs if r.get("role")).most_common(2),
        "kd": round(k / max(1, d), 2), "acs": _avg(r.get("acs") for r in rs), "kast": _avg(r.get("kast") for r in rs),
        "first_kills": sum(int(r.get("fk") or 0) for r in rs),
        "best_map": {"map": best_map[0], "win_pct": round(100 * best_map[1]), "games": best_map[2]} if best_map else None,
        "maps": sorted(((m, round(100 * sum(w) / len(w)), len(w)) for m, w in maps.items()), key=lambda x: -x[2])[:5],
        "acs_change": round(acs_new - acs_old, 1) if acs_new is not None and acs_old is not None and half >= 3 else None,
        "form": ["W" if (r.get("won") or 0) >= 1 else ("D" if (r.get("won") or 0) == 0.5 else "L") for r in rs[:10]],
    }


def team(cards: list[dict]) -> dict:
    """The team's lines from its players' recaps: most games, biggest improvement, best K/D."""
    live = [c for c in cards if c["stats"].get("games")]
    if not live:
        return {}
    imp = [c for c in live if c["stats"].get("acs_change") is not None]
    return {"most_games": max(live, key=lambda c: c["stats"]["games"])["name"],
            "best_kd": max(live, key=lambda c: c["stats"]["kd"])["name"],
            "improved": max(imp, key=lambda c: c["stats"]["acs_change"])["name"] if imp else None}
