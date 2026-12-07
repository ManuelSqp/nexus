"""4.92: the team's own reminders. As many as the team wants, each one:

  on     which days: "match" (the Premier match days you play), "practice" (Riot's practice queue), "team" (your own
         practice days), "event" (scrims, training matches, tournaments)
  when   "before": an amount of minutes, hours or days before the start ("2 h before", "3 days before"), or
         "at": a time some days before ("the day before at 18:00", "on the day at 12:00")
  who    "unanswered" (haven't marked the day), "all" (the whole roster), "playing" (said yes or maybe)
  to     "discord" (the team's webhook, pinging those with a Discord ID) and/or "app" (the bell, push on phones and
         browsers, Windows notifications in the Nexus app)
  text   an optional line of your own
  again  5.6, only for "unanswered": ask again every so many hours (up to 3 times) while somebody still hasn't
         answered, until the thing starts

Every message has the link to the availability page (the right week). Each reminder fires once per day it's for, in
the 5-minute tick after its time, until the thing starts; never for times before the reminder was made (adding "a week
before" doesn't fire for the match in two days)."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

KINDS = {"match": "Matches", "practice": "Premier practice", "team": "Team practice", "event": "Scrims & training"}
WHO = {"unanswered": "those who haven't answered", "all": "everyone", "playing": "those who are playing",
       "late": "those playing who aren't here yet"}       # 5.70: "I'm here" on the match screen
WHO_LINE = {"unanswered": "No answer yet", "all": "Everyone", "playing": "Playing", "late": "Not here yet"}
TO = {"discord": "Discord", "app": "app"}
UNITS = {"m": 1, "h": 60, "d": 1440}
UNIT_NAMES = {"m": ("minute", "minutes"), "h": ("hour", "hours"), "d": ("day", "days")}
MAX = 30
UNTIMED = "20:00"                  # an event without a time counts as starting at 20:00
KEEP_SENT_DAYS = 30
AGAIN_HOURS = (0, 6, 12, 24)       # 5.6: "ask again every …" (0: once)
AGAIN_MAX = 3
PRESETS = [                        # one click on the page: the usual ones
    {"label": "2 days before, to those who haven't answered (again every 12 h)", "on": ["match", "event"], "mode": "before",
     "amount": 2, "unit": "d", "who": "unanswered", "again": 12},
    {"label": "The day before at 18:00, to everyone", "on": ["match"], "mode": "at", "days": 1, "at": "18:00", "who": "all"},
    {"label": "1 hour before, to those who are playing", "on": ["match", "team", "event"], "mode": "before", "amount": 1,
     "unit": "h", "who": "playing"},
    {"label": "At start time, to those playing who aren't here yet", "on": ["match", "event"], "mode": "before", "amount": 1,
     "unit": "m", "who": "late"},                                                              # 5.70
]


def _int(v, lo: int, hi: int, default: int) -> int:
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def clean(f, now: datetime | None = None) -> dict | None:
    """A reminder from a form (or a dict). None if it's for no days or sent nowhere."""
    def many(k):
        return f.getlist(k) if hasattr(f, "getlist") else list(f.get(k) or [])
    on = [k for k in KINDS if k in many("on")]
    to = [k for k in TO if k in many("to")]
    if not on or not to:
        return None
    mode = "at" if f.get("mode") == "at" else "before"
    at = str(f.get("at") or "18:00")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at):
        at = "18:00"
    unit = f.get("unit") if f.get("unit") in UNITS else "h"
    r = {"on": on, "mode": mode, "who": f.get("who") if f.get("who") in WHO else "unanswered", "to": to,
         "text": " ".join(str(f.get("text") or "").split())[:200], "off": False,
         "created": (now or datetime.now()).isoformat(timespec="seconds")}
    again = _int(f.get("again"), 0, 24, 0)
    if r["who"] == "unanswered" and again in AGAIN_HOURS[1:]:
        r["again"] = again
    if mode == "at":
        r.update(days=_int(f.get("days"), 0, 14, 1), at=at)
    else:
        r.update(amount=_int(f.get("amount"), 1, 14 * 24 * 60 // UNITS[unit], 2), unit=unit)
    return r


def start_of(col: dict) -> datetime:
    t = col.get("time") or UNTIMED
    try:
        hh, mm = (int(x) for x in t.split(":"))
    except ValueError:
        hh, mm = 20, 0
    d = date.fromisoformat(col["date"])
    return datetime(d.year, d.month, d.day, hh, mm)


def fire_at(rem: dict, col: dict) -> datetime:
    if rem.get("mode") == "at":
        d = date.fromisoformat(col["date"]) - timedelta(days=int(rem.get("days") or 0))
        hh, mm = (int(x) for x in str(rem.get("at") or "18:00").split(":"))
        return datetime(d.year, d.month, d.day, hh, mm)
    return start_of(col) - timedelta(minutes=int(rem.get("amount") or 0) * UNITS.get(rem.get("unit"), 60))


def applies(rem: dict, col: dict) -> bool:
    if rem.get("off") or col.get("kind") not in (rem.get("on") or []):
        return False
    return col["kind"] != "match" or bool(col.get("ours"))


def key(rem: dict, col: dict) -> str:
    return f"{rem['id']}|{col['day']}"


def times(rem: dict, col: dict) -> list[tuple[str, datetime]]:
    """(sent key, when) for every time this reminder goes out for this day: the first, then (5.6, "unanswered" with
    "again") every so many hours, up to AGAIN_MAX more times."""
    first = fire_at(rem, col)
    out = [(key(rem, col), first)]
    hours = int(rem.get("again") or 0) if rem.get("who") == "unanswered" else 0
    if hours > 0:
        out += [(f"{key(rem, col)}#{k}", first + timedelta(hours=hours * k)) for k in range(1, AGAIN_MAX + 1)]
    return out


def due(rems: list[dict], cols: list[dict], now: datetime, sent: dict) -> list[tuple[dict, dict]]:
    """(reminder, day) pairs whose time has come: after the reminder's time (and after it was made), before the
    thing starts, not sent yet. A repeat that's due counts once, even if several were missed (Nexus was off)."""
    out = []
    for r in rems:
        try:
            made = datetime.fromisoformat(r.get("created") or "2000-01-01T00:00:00")
        except ValueError:
            made = datetime(2000, 1, 1)
        for c in cols:
            if not applies(r, c) or now >= start_of(c):
                continue
            if any(k not in sent and made <= at <= now for k, at in times(r, c)):
                out.append((r, c))
    return out


def mark(sent: dict, rem: dict, col: dict, now: datetime) -> None:
    """Everything of this reminder for this day up to now counts as sent."""
    for k, at in times(rem, col):
        if at <= now:
            sent[k] = now.date().isoformat()


def next_for(rem: dict, cols: list[dict], now: datetime) -> tuple[dict, datetime] | None:
    """The next day this reminder is for and when it goes out (for the list and "send now")."""
    for c in cols:
        if applies(rem, c) and now < start_of(c):
            return c, fire_at(rem, c)
    return None


def prune(sent: dict, today: date) -> dict:
    cut = (today - timedelta(days=KEEP_SENT_DAYS)).isoformat()
    return {k: v for k, v in sent.items() if str(v) >= cut}


def when_text(rem: dict) -> str:
    if rem.get("mode") == "at":
        n = int(rem.get("days") or 0)
        day = "On the day" if n == 0 else ("The day before" if n == 1 else f"{n} days before")
        return f"{day} at {rem.get('at')}"
    n, u = int(rem.get("amount") or 0), rem.get("unit") or "h"
    return f"{n} {UNIT_NAMES[u][0 if n == 1 else 1]} before"


def again_text(rem: dict) -> str:
    h = int(rem.get("again") or 0) if rem.get("who") == "unanswered" else 0
    return f"again every {h} h until answered (up to {AGAIN_MAX}×)" if h else ""


def describe(rem: dict) -> str:
    """'2 days before · Matches, Scrims & training · to those who haven't answered · Discord + app'"""
    parts = [when_text(rem), ", ".join(KINDS[k] for k in rem.get("on") or [] if k in KINDS),
             "to " + WHO.get(rem.get("who"), "everyone"), " + ".join(TO[k] for k in rem.get("to") or [] if k in TO)]
    if again_text(rem):
        parts.insert(1, again_text(rem))
    return " · ".join(parts)


def who_of(rem: dict, s: dict, members: list[dict]) -> list[dict]:
    """The players this reminder is for on that day (s: the day's summary)."""
    w = rem.get("who")
    if w == "unanswered":
        return list(s.get("unknown") or [])
    if w == "playing":
        return list(s.get("yes") or []) + list(s.get("maybe") or [])
    if w == "late":                                        # 5.70: said yes, but no "I'm here" on the match screen
        here = set(s.get("ready") or [])
        return [m for m in list(s.get("yes") or []) + list(s.get("maybe") or []) if m["pid"] not in here]
    return list(members)


def headline(col: dict) -> str:
    """'Match Sat 05.12. 20:00' / 'Scrim Thu 03.12. 19:30 (vs Team X)'"""
    out = f"{col.get('what') or 'Match'} {col.get('label') or col.get('date')}"
    if col.get("time"):
        out += f" {col['time']}"
    if col.get("title"):
        out += f" ({col['title']})"
    return out


def week_offset(col: dict, today: date) -> int:
    d = date.fromisoformat(col["date"])
    return ((d - timedelta(days=d.weekday())) - (today - timedelta(days=today.weekday()))).days // 7


def discord_text(rem: dict, col: dict, s: dict, people: list[dict], ids: dict, team: str, url: str,
                 line: str = "") -> tuple[str, list[str]]:
    """(message, Discord ids to allow pinging). line: the day's summary line (who's in, who's missing)."""
    head = f"⏰ **{team}: {headline(col)}**" + (f" on **{col['map']}**" if col.get("map") else "")
    out = [head]
    if rem.get("text"):
        out.append(rem["text"])
    ping, names = [], []
    for m in people:
        did = ids.get(m["pid"])
        if did:
            names.append(f"<@{did}>")
            ping.append(did)
        else:
            names.append(m["name"])
    if names:
        out.append(f"**{WHO_LINE.get(rem.get('who'), 'Everyone')}:** " + ", ".join(names))
    if line:
        out.append(line)
    if url:
        out.append(("Can you play? Mark it here: " if rem.get("who") == "unanswered" else "Availability: ") + url)
    return "\n".join(out)[:1900], sorted(set(ping))


def app_text(rem: dict, col: dict, team: str, line: str = "") -> tuple[str, str]:
    """(title, body) for the bell / push / Windows."""
    title = f"{team}: {headline(col)}"
    if rem.get("text"):
        body = rem["text"]
    elif rem.get("who") == "unanswered":
        body = "Can you play? You haven't marked this day yet: tap to answer."
    elif rem.get("who") == "playing":
        body = "You're down to play" + (f" on {col['map']}" if col.get("map") else "") + "."
    else:
        body = line or "Tap to see who's playing."
    return title, body
