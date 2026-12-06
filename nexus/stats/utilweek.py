"""5.52: utility over the weeks, for a player's Progress tab and for Ask the coach.

Two sources:
- every stored game with ability counts (rows' "casts", "no_util"): abilities per round and the share of deaths in
  rounds you used none, per week;
- the reports with a replay file (5.44's Utility part, report["utility"]): per round the abilities, how many before
  the round's first fight, deaths with nothing used; per week for the player.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

WEEKS = 8


def _monday(iso: str | None) -> date | None:
    try:
        d = datetime.fromisoformat(str(iso or "").replace("Z", "+00:00")).astimezone().date()
    except ValueError:
        return None
    return d - timedelta(days=d.weekday())


def from_rows(rows: list[dict], weeks: int = WEEKS, today: date | None = None) -> list[dict]:
    """[{week (Monday), games, per_round, dry_pct}] for the last `weeks` weeks, oldest first (None: no data)."""
    today = today or date.today()
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks - 1)
    acc: dict[date, list] = defaultdict(lambda: [0, 0, 0, 0, 0])      # games, casts, rounds, dry deaths, deaths
    for r in rows:
        w = _monday(r.get("started_at"))
        c = r.get("casts")
        if w is None or w < start or not isinstance(c, dict):
            continue
        a = acc[w]
        a[0] += 1
        a[1] += sum(int(v or 0) for v in c.values())
        a[2] += int(r.get("rounds") or 0)
        nu = r.get("no_util") or [0, 0]
        a[3] += nu[0]
        a[4] += nu[1]
    out = []
    for i in range(weeks):
        w = start + timedelta(weeks=i)
        g, c, n, dry, d = acc.get(w, [0, 0, 0, 0, 0])
        out.append({"week": w, "games": g, "per_round": round(c / n, 2) if n else None,
                    "dry_pct": round(100 * dry / d) if d >= 3 else None})
    return out


def from_reports(items: list[tuple[str, dict]], name: str, weeks: int = WEEKS, today: date | None = None) -> list[dict]:
    """items: [(the match's start, report["utility"])]; name: the player's in-game name. -> per week
    [{week, matches, avg, pre_pct, dry_deaths (per match)}], oldest first, only weeks with a report."""
    today = today or date.today()
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks - 1)
    acc: dict[date, list] = defaultdict(lambda: [0, 0, 0, 0, 0])     # matches, uses, rounds, before first fight, dry
    for when, ut in items:
        w = _monday(when)
        if w is None or w < start or not isinstance(ut, dict):
            continue
        p = next((x for x in ut.get("players") or [] if str(x.get("name", "")).lower() == name.lower()), None)
        if p is None:
            continue
        known = [x for x in p.get("per") or [] if x]
        a = acc[w]
        a[0] += 1
        a[1] += sum(x[0] for x in known)
        a[2] += len(known)
        a[3] += sum(x[1] for x in known)
        a[4] += sum(1 for x in known if x[2])
    return [{"week": w, "matches": a[0], "avg": round(a[1] / a[2], 1) if a[2] else None,
             "pre_pct": round(100 * a[3] / a[1]) if a[1] else None, "dry_deaths": round(a[4] / a[0], 1)}
            for w, a in sorted(acc.items())]


def trend(vals: list[float | None]) -> str:
    """'up' / 'down' / 'same' from the last 3 weeks with data against the 3 before (""): too little."""
    v = [x for x in vals if x is not None]
    if len(v) < 4:
        return ""
    k = min(3, len(v) // 2)
    a, b = sum(v[-k:]) / k, sum(v[-2 * k:-k]) / k
    if not b:
        return ""
    ch = (a - b) / b
    return "up" if ch >= 0.08 else "down" if ch <= -0.08 else "same"


def coach_facts(rows: list[dict], reports: list[tuple[str, dict]], name: str) -> dict | None:
    """What Ask the coach gets about the player's utility (None: nothing to say)."""
    wk = [w for w in from_rows(rows) if w["games"]]
    rp = from_reports(reports, name)
    if not wk and not rp:
        return None
    out = {}
    if wk:
        out["abilities_per_round_by_week"] = [{"week": w["week"].isoformat(), "games": w["games"], "per_round": w["per_round"],
                                               "deaths_with_no_ability_used": None if w["dry_pct"] is None else f"{w['dry_pct']}%"}
                                              for w in wk]
        out["abilities_trend"] = trend([w["per_round"] for w in wk]) or "too few weeks"
    if rp:
        out["from_replay_files"] = [{"week": w["week"].isoformat(), "matches": w["matches"], "abilities_per_round": w["avg"],
                                     "used_before_the_first_fight": None if w["pre_pct"] is None else f"{w['pre_pct']}%",
                                     "deaths_with_nothing_used_per_match": w["dry_deaths"]} for w in rp]
        out["before_first_fight_trend"] = trend([w["pre_pct"] for w in rp]) or "too few weeks"
    return out
