"""5.59: your week by email (Account › In-game name and email › "Email me my week"). Monday morning, one plain-text
email per account: per player of yours the last 7 days (games, won, ACS, K/D) against the 4 weeks before, the days
you practised and your streak, and the first lines of the coach's letter of the week when there is one.

week_text() is plain data in, (subject, body) out; web/weekmail.py sends it through Settings › Email."""
from __future__ import annotations

import datetime as dt

SEND_DAY = 0                  # Monday
SEND_HOUR = 8                 # from this hour, server time
LETTER_CHARS = 600


def _when(r: dict) -> dt.datetime | None:
    try:
        d = dt.datetime.fromisoformat(str(r.get("started_at") or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def numbers(rows: list[dict]) -> dict | None:
    if not rows:
        return None
    deaths = sum(r.get("deaths", 0) for r in rows)
    won = sum(1 for r in rows if r.get("won"))
    return {"games": len(rows), "won": won, "wr": round(100 * won / len(rows)),
            "acs": round(sum(r.get("acs", 0) for r in rows) / len(rows)),
            "kd": round(sum(r.get("kills", 0) for r in rows) / deaths, 2) if deaths else None}


def split(rows: list[dict], now: dt.datetime) -> tuple[list[dict], list[dict]]:
    """(the last 7 days, the 28 days before them)."""
    week, before = [], []
    for r in rows:
        d = _when(r)
        if d is None:
            continue
        age = (now - d).total_seconds() / 86400
        if 0 <= age < 7:
            week.append(r)
        elif 7 <= age < 35:
            before.append(r)
    return week, before


def _diff(a, b, unit: str = "") -> str:
    if a is None or b is None:
        return ""
    d = a - b
    if abs(d) < (0.005 if isinstance(d, float) else 1):
        return " (same as before)"
    return f" ({'+' if d > 0 else '-'}{abs(round(d, 2)) if isinstance(d, float) else abs(d)}{unit} on the 4 weeks before)"


def team_text(team: dict, now: dt.datetime, site: str = "") -> str | None:
    """5.68: the captain's part: a team the account owns. team: {name, tid, members: [{name, rows, days}], goals: int,
    next: str}. The games 2+ of them played together this week, and who practised how often. None: nothing happened."""
    since = (now - dt.timedelta(days=7)).date()
    by: dict[str, list] = {}
    for m in team.get("members") or []:
        for r in split(m.get("rows") or [], now)[0]:
            if r.get("match_id"):
                by.setdefault(r["match_id"], []).append(r)
    together = [rs[0] for rs in by.values() if len(rs) >= 2]
    practice = []
    for m in team.get("members") or []:
        n = sum(1 for d in (m.get("days") or {}) if since < dt.date.fromisoformat(d) <= now.date())
        practice.append((m["name"], n))
    if not together and not any(n for _, n in practice):
        return None
    won = sum(1 for r in together if r.get("won"))
    lines = [f"Team {team['name']} (you're the captain)"]
    lines.append(f"  Together: {len(together)} games, {won} won" if together else "  No games together this week.")
    lines.append("  Practice: " + ", ".join(f"{n} {k} days" for n, k in sorted(practice, key=lambda x: -x[1])))
    lazy = [n for n, k in practice if k == 0]
    if lazy:
        lines.append("  Didn't practise: " + ", ".join(lazy))
    if team.get("goals"):
        lines.append(f"  Goals in the pool: {team['goals']}")
    if team.get("next"):
        lines.append(f"  Next: {team['next']}")
    if site and team.get("tid"):
        lines.append(f"  {site.rstrip('/')}/teams/{team['tid']}/practice")
    return "\n".join(lines)


def admin_text(checks: list[dict], counts: dict, site: str = "") -> str:
    """5.77: the server's week for an admin: the health checks (what's red or yellow), accounts, teams, players, and
    what was used most (Settings › Usage)."""
    bad = [c for c in checks if c.get("state") == "bad"]
    warn = [c for c in checks if c.get("state") == "warn"]
    lines = ["Your Nexus server (you're an admin)"]
    if not bad and not warn:
        lines.append(f"  All {len(checks)} health checks are fine.")
    for c in bad:
        lines.append(f"  ✗ {c.get('title')}: {c.get('detail') or ''}".rstrip(": "))
    for c in warn:
        lines.append(f"  ! {c.get('title')}: {c.get('detail') or ''}".rstrip(": "))
    lines.append(f"  {counts.get('users', 0)} accounts, {counts.get('teams', 0)} teams, {counts.get('players', 0)} players.")
    if counts.get("top"):
        lines.append("  Used most this week: " + ", ".join(counts["top"]))
    if site:
        lines.append(f"  {site.rstrip('/')}/settings")
    return "\n".join(lines)


def week_text(user: str, players: list[dict], now: dt.datetime, site: str = "",
              teams: list[str] | None = None) -> tuple[str, str] | None:
    """user: the account (for the log; the email goes to its own inbox). players: [{name, rows, days: {ISO day: [...]}, streak: {now, best}, letter: str, pid}]. None when there's
    nothing to tell (no games and no practice in the 7 days)."""
    since = (now - dt.timedelta(days=7)).date()
    parts, any_news, total = [], False, 0
    for p in players:
        week, before = split(p.get("rows") or [], now)
        a, b = numbers(week), numbers(before)
        days = sorted(d for d in (p.get("days") or {}) if since < dt.date.fromisoformat(d) <= now.date())
        lines = [f"{p['name']}"]
        if a:
            any_news = True
            total += a["games"]
            per_week_before = round(b["games"] / 4, 1) if b else None
            lines.append(f"  Games: {a['games']}, {a['won']} won ({a['wr']} %)" + (_diff(a["wr"], b["wr"], " points") if b else ""))
            lines.append(f"  ACS {a['acs']}" + (_diff(a["acs"], b["acs"]) if b else "")
                         + (f" · K/D {a['kd']}" + (_diff(a["kd"], b["kd"]) if b and b["kd"] is not None else "") if a["kd"] is not None else ""))
            if per_week_before is not None:
                lines.append(f"  Usually {per_week_before} games a week")
        else:
            lines.append("  No games this week.")
        if days:
            any_news = True
            st = p.get("streak") or {}
            lines.append(f"  Practised on {len(days)} of 7 days" + (f" · streak {st['now']} days (best {st['best']})" if st.get("now") else ""))
        if p.get("letter"):
            text = " ".join(str(p["letter"]).split())
            lines.append("  From the coach: " + (text[:LETTER_CHARS].rsplit(" ", 1)[0] + " …" if len(text) > LETTER_CHARS else text))
        if site and p.get("pid"):
            lines.append(f"  {site.rstrip('/')}/profiles/{p['pid']}/progress")
        parts.append("\n".join(lines))
    if teams:                                              # 5.68: the captain's teams
        parts += teams
        any_news = True
    if not any_news:
        return None
    subject = f"Your week in Nexus: {total} games" if total else "Your week in Nexus"
    head = f"Hi,\n\nyour week from {since.strftime('%d.%m.')} to {now.strftime('%d.%m.%Y')}:\n"
    foot = ("\n\n—\nNexus sends this on Mondays because you ticked \"Email me my week\" in your account. Untick it there to stop it."
            + (f"\n{site.rstrip('/')}/account" if site else ""))
    return subject, head + "\n\n" + "\n\n".join(parts) + foot
