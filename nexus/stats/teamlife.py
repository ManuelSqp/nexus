"""5.76: team life. The month at a glance (calendar grid), duties that rotate each week (who books scrims, who scouts,
who runs the review), messages when a run of wins or losses starts or ends, and milestones (birthdays, the 100th game
together, the first Premier win). Plain data in, plain data out."""
from __future__ import annotations

from datetime import date, timedelta

DUTIES_MAX = 8
MILESTONE_GAMES = (50, 100, 250, 500, 1000)
STREAK_AT = 3


# ---------------------------------------------------------------- the month
def month_grid(year: int, month: int, cols: list[dict]) -> list[list[dict]]:
    """Weeks (Mon–Sun) covering the month: [[{date, day, in_month, today, items: [col]}]]."""
    first = date(year, month, 1)
    start = first - timedelta(days=first.weekday())
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    end = nxt + timedelta(days=(6 - (nxt - timedelta(days=1)).weekday()) % 7)
    by: dict[str, list] = {}
    for c in cols:
        by.setdefault(c["date"], []).append(c)
    today = date.today()
    weeks, d = [], start
    while d < end or len(weeks) == 0 or d.weekday() != 0:
        if d.weekday() == 0:
            weeks.append([])
        weeks[-1].append({"date": d.isoformat(), "day": d.day, "in_month": d.month == month, "today": d == today,
                          "items": sorted(by.get(d.isoformat(), []), key=lambda c: c.get("time") or "")})
        d += timedelta(days=1)
        if d >= end and d.weekday() == 0:
            break
    return weeks


# ---------------------------------------------------------------- duties
def duty_week(d: date) -> int:
    return d.isocalendar()[1] + 53 * d.isocalendar()[0]


def duties_for(duties: list[str], people: list[tuple[int, str]], d: date) -> list[dict]:
    """Each duty goes to the next person every week: [{duty, pid, name}]."""
    if not duties or not people:
        return []
    w = duty_week(d)
    return [{"duty": du, "pid": people[(w + i) % len(people)][0], "name": people[(w + i) % len(people)][1]}
            for i, du in enumerate(duties[:DUTIES_MAX])]


# ---------------------------------------------------------------- streaks
def run_of(results: list[bool]) -> tuple[bool | None, int]:
    """(won?, how many in a row at the end) for results oldest first."""
    if not results:
        return None, 0
    last, n = results[-1], 0
    for r in reversed(results):
        if r != last:
            break
        n += 1
    return last, n


def streak_message(team: str, results: list[bool], before: list[bool]) -> str | None:
    """A message when a run of STREAK_AT+ starts growing (on each new game of it) or a run like that ends."""
    won, n = run_of(results)
    pwon, pn = run_of(before)
    if won is None or results == before:
        return None
    if n >= STREAK_AT and (pwon == won and pn == n - 1):
        return (f"🔥 **{team}**: {n} wins in a row. Keep doing what works." if won else
                f"🧊 **{team}**: {n} losses in a row. Breathe: one review, one simple plan, play together.")
    if pn >= STREAK_AT and pwon != won:
        return (f"⛔ **{team}**: the run of {pn} wins ended. One loss, nothing more: same plan next game." if pwon else
                f"✅ **{team}**: the run of {pn} losses is over. Good, that's the one to build on.")
    return None


# ---------------------------------------------------------------- milestones
def milestones(games_together: int, before: int, premier_wins: int, premier_before: int) -> list[str]:
    out = []
    for m in MILESTONE_GAMES:
        if before < m <= games_together:
            out.append(f"🎉 {m} games together!")
    if premier_before == 0 and premier_wins >= 1:
        out.append("🏆 Your first Premier win!")
    return out


def birthdays_today(people: list[tuple[str, str]], today: date) -> list[str]:
    """people: [(name, "MM-DD")]."""
    md = today.strftime("%m-%d")
    return [n for n, b in people if b == md]


def clean_birthday(s: str) -> str | None:
    """'24.03.' / '24.3' / '03-24' -> '03-24'."""
    s = (s or "").strip().strip(".")
    try:
        if "-" in s:
            m, d = (int(x) for x in s.split("-")[-2:])
        else:
            d, m = (int(x) for x in s.split(".")[:2])
        date(2024, m, d)
    except (ValueError, TypeError):
        return None
    return f"{m:02d}-{d:02d}"
