"""5.91: your year in Valorant ("Wrapped"): a few big numbers, one card each, from the game rows (stats/games.py) of
one year, plus your practice. Plain data."""
from __future__ import annotations

from collections import Counter

MIN_GAMES = 5


def _won(r: dict) -> bool:
    return (r.get("won") or 0) >= 1


def build(rows: list[dict], year: int, practice_days: list[str] | None = None, trainer_runs: list[dict] | None = None) -> dict | None:
    """-> {year, games, ...} or None with fewer than MIN_GAMES games that year."""
    y = str(year)
    rs = sorted((r for r in rows if str(r.get("started_at") or "")[:4] == y), key=lambda r: str(r.get("started_at")))
    if len(rs) < MIN_GAMES:
        return None
    wins = sum(1 for r in rs if _won(r))
    rounds = sum(int(r.get("rounds") or 0) for r in rs)
    agents = Counter(r.get("agent") for r in rs if r.get("agent"))
    maps = Counter(r.get("map") for r in rs if r.get("map"))
    map_win = {m: round(100 * sum(1 for r in rs if r.get("map") == m and _won(r)) / n) for m, n in maps.items() if n >= 5}
    best = max(rs, key=lambda r: float(r.get("acs") or 0))
    most = max(rs, key=lambda r: int(r.get("kills") or 0))
    streak = cur = 0
    for r in rs:
        cur = cur + 1 if _won(r) else 0
        streak = max(streak, cur)
    shots = [0, 0, 0]
    for r in rs:
        s = r.get("shots")
        if isinstance(s, list) and len(s) == 3:
            shots = [a + int(b or 0) for a, b in zip(shots, s)]
    months = Counter(str(r.get("started_at"))[:7] for r in rs)
    month_win = {m: sum(1 for r in rs if str(r.get("started_at"))[:7] == m and _won(r)) / n for m, n in months.items() if n >= 5}
    pd = [d for d in (practice_days or []) if d[:4] == y]
    runs = [r for r in (trainer_runs or []) if str(r.get("d") or "")[:4] == y]
    kills = sum(int(r.get("kills") or 0) for r in rs)
    return {
        "kills_fmt": f"{kills:,}".replace(",", "’"),
        "year": year, "games": len(rs), "wins": wins, "win_pct": round(100 * wins / len(rs)),
        "hours": round(rounds * 100 / 3600),                       # about 100 s a round, buy phase included
        "kills": sum(int(r.get("kills") or 0) for r in rs), "first_kills": sum(int(r.get("fk") or 0) for r in rs),
        "agents": agents.most_common(3), "agent_count": len(agents),
        "map": maps.most_common(1)[0] if maps else None,
        "best_map": max(map_win.items(), key=lambda x: x[1]) if map_win else None,
        "best_game": {"acs": round(float(best.get("acs") or 0)), "agent": best.get("agent"), "map": best.get("map"),
                      "kills": best.get("kills"), "deaths": best.get("deaths"), "at": str(best.get("started_at"))[:10]},
        "most_kills": {"kills": most.get("kills"), "agent": most.get("agent"), "map": most.get("map")},
        "streak": streak, "hs": round(100 * shots[0] / sum(shots)) if sum(shots) else None,
        "best_month": max(month_win.items(), key=lambda x: x[1])[0] if month_win else None,
        "practice_days": len(set(pd)), "trainer_runs": len(runs),
    }


def years(rows: list[dict]) -> list[int]:
    c = Counter(str(r.get("started_at") or "")[:4] for r in rows)
    return sorted((int(y) for y, n in c.items() if y.isdigit() and n >= MIN_GAMES), reverse=True)
