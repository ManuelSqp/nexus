"""5.66: a role swap week (Team › Roles). Two players take each other's team role for TRIAL_DAYS: their assigned roles
are swapped for the week (so comps, drills for your role and the strat jobs follow), and at the end Nexus puts each
one's games of the week next to his last 30 days before it, his fit for the new role, and the team's win rate, and
says whether the swap looks worth keeping. Keep makes it permanent, Back puts the old roles back.

Plain data: rows are game rows (stats/games.py); nothing calls a model."""
from __future__ import annotations

from datetime import date, timedelta

from .roledays import day_of, perf
from .teamroles import metrics, scores

TRIAL_DAYS = 7
BEFORE_DAYS = 30
MIN_GAMES = 3                 # games in the week before the numbers say anything


def window(rows: list[dict], start: date, end: date) -> list[dict]:
    return [r for r in rows if (d := day_of(r)) is not None and start <= d <= end]


def player(rows: list[dict], start: date, end: date, new_role: str, old_role: str) -> dict:
    """{before, during (perf), fit_new_before, fit_new_during, fit_old_before}."""
    before = window(rows, start - timedelta(days=BEFORE_DAYS), start - timedelta(days=1))
    during = window(rows, start, end)
    fb, fd = scores(metrics(before)), scores(metrics(during), min_games=1)
    fit = lambda f, r: (f.get(r) or {}).get("score")                  # noqa: E731
    return {"before": perf(before), "during": perf(during), "fit_new_before": fit(fb, new_role),
            "fit_new_during": fit(fd, new_role), "fit_old_before": fit(fb, old_role)}


def verdict(a: dict, b: dict, team_before: dict, team_during: dict) -> dict:
    """{call: keep | back | wait, why: [lines]}"""
    if min(a["during"].get("games", 0), b["during"].get("games", 0)) < MIN_GAMES:
        return {"call": "wait", "why": [f"Fewer than {MIN_GAMES} games each in the new roles: not enough to say."]}
    why, plus, minus = [], 0, 0
    for name, p in (("a", a), ("b", b)):
        nb, nd = p.get("fit_new_before"), p.get("fit_new_during")
        if nb is not None and nd is not None:
            if nd - nb >= 5:
                plus += 1
                why.append(f"{name}: fits the new role better than before ({nb} → {nd})")
            elif nb - nd >= 5:
                minus += 1
                why.append(f"{name}: fits the new role worse than before ({nb} → {nd})")
        kb, kd = p["before"].get("kast"), p["during"].get("kast")
        if kb is not None and kd is not None and abs(kd - kb) >= 0.04:
            plus, minus = (plus + 1, minus) if kd > kb else (plus, minus + 1)
            why.append(f"{name}: KAST {kb:.0%} → {kd:.0%}")
    wb, wd = team_before.get("win"), team_during.get("win")
    if wb is not None and wd is not None and team_during.get("games", 0) >= MIN_GAMES and abs(wd - wb) >= 0.1:
        plus, minus = (plus + 2, minus) if wd > wb else (plus, minus + 2)
        why.append(f"the team won {wd:.0%} of its games (before: {wb:.0%})")
    call = "keep" if plus > minus else "back" if minus > plus else "wait"
    if call == "wait":
        why.append("No clear difference yet: another week, or decide by feel.")
    return {"call": call, "why": why}


def team_games(rows_by_pid: dict[int, list[dict]], start: date, end: date) -> dict:
    """The team's games in the window: matches 3+ of the players played (by match id), as perf."""
    seen: dict[str, dict] = {}
    count: dict[str, int] = {}
    for rows in rows_by_pid.values():
        for r in window(rows, start, end):
            mid = r.get("match_id")
            if mid:
                count[mid] = count.get(mid, 0) + 1
                seen.setdefault(mid, r)
    return perf([seen[m] for m, n in count.items() if n >= 3])
