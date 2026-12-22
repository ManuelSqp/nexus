"""5.152.0: your numbers as a CSV file, for Excel, Google Sheets or your own scripts: matches, rank or aim trainer runs,
for the last 30 or 90 days, a year, everything, or from one day to another."""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta

RANGES = {"30": "Last 30 days", "90": "Last 90 days", "365": "Last year", "all": "Everything", "own": "From … to …"}
WHAT = {"matches": "Matches", "rank": "Rank and RR", "aim": "Aim trainer runs"}
MATCH = ["date", "time", "queue", "map", "agent", "role", "result", "score", "rounds", "kills", "deaths", "assists", "kd", "acs", "adr", "headshot_pct",
         "kast_pct", "first_kills", "first_deaths", "trade_kills", "traded_deaths", "attack_won", "attack_rounds", "defense_won", "defense_rounds",
         "rank", "rr_change", "round_data", "match_id"]
RANK = ["date", "time", "map", "rank", "rr", "rr_change", "match_id"]
AIM = ["date", "time", "scenario", "skill", "score", "accuracy_pct", "reaction_ms", "seconds", "sens"]


def bounds(rng: str, since: str = "", until: str = "", today: date | None = None) -> tuple[date | None, date | None]:
    """The first and last day (both in it); None: open. A wrong date or an unknown range: everything."""
    today = today or date.today()
    if rng in ("30", "90", "365"):
        return today - timedelta(days=int(rng) - 1), today
    if rng != "own":
        return None, None

    def day(s: str) -> date | None:
        try:
            return date.fromisoformat(str(s or "").strip())
        except ValueError:
            return None
    a, b = day(since), day(until)
    return (b, a) if a and b and a > b else (a, b)


def when(v) -> datetime | None:
    """A game's time (ISO text) or a run's (seconds) in the server's time zone."""
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v)
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d.astimezone().replace(tzinfo=None) if d.tzinfo else d
    except (ValueError, OverflowError, OSError):
        return None


def within(xs: list, key, since: date | None, until: date | None) -> list[tuple[datetime, object]]:
    """[(time, x)] of the ones in the range, newest first; ones without a readable time only without a range."""
    out = []
    for x in xs:
        d = when(key(x))
        if d is None or (since and d.date() < since) or (until and d.date() > until):
            continue
        out.append((d, x))
    return sorted(out, key=lambda t: t[0], reverse=True)


def _r(a, b, n: int = 2, k: float = 1):
    return round(k * a / b, n) if a is not None and b else ""


def match_row(d: datetime, r: dict, rank: dict[str, dict] | None = None) -> list:
    shots = (r.get("shots") or [0, 0, 0])[:3]
    sides = r.get("sides") or {}
    rk = (rank or {}).get(r.get("match_id")) or {}
    full = r.get("source") == "full"
    won = r.get("won")
    side = lambda s, i: (sides.get(s) or ["", ""])[i]     # noqa: E731
    g = lambda k: r.get(k) if r.get(k) is not None else ""      # noqa: E731
    return [d.strftime("%Y-%m-%d"), d.strftime("%H:%M"), g("queue"), g("map"), g("agent"), g("role"),
            "win" if won == 1 else "loss" if won == 0 else "draw", g("score"), g("rounds"), g("kills"), g("deaths"), g("assists"),
            _r(r.get("kills"), r.get("deaths") or 1), round(r["acs"]) if r.get("acs") else "", round(r["adr"]) if r.get("adr") else "",
            _r(shots[0], sum(shots), 1, 100), _r(r.get("kast"), r.get("rounds"), 1, 100) if full else "", g("fk") if full else "", g("fd") if full else "",
            g("trade_kills") if full else "", g("traded_deaths") if full else "", side("attack", 1), side("attack", 0), side("defense", 1), side("defense", 0),
            rk.get("name") or "", rk["change"] if rk.get("change") is not None else "", "yes" if full else "no", g("match_id")]


def _safe(v):
    """A text that a spreadsheet would run as a formula becomes plain text."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def text(header: list[str], rows: list[list], semicolon: bool = False) -> str:
    """semicolon: what Excel in German-speaking countries expects. Starts with a BOM, so Excel reads it as UTF-8."""
    f = io.StringIO()
    w = csv.writer(f, delimiter=";" if semicolon else ",", lineterminator="\r\n")
    w.writerow(header)
    w.writerows([[_safe(v) for v in r] for r in rows])
    return "\ufeff" + f.getvalue()
