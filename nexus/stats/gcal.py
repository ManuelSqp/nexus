"""5.69: two-way Google Calendar sync for a team (Team › Settings › Google Calendar). Plain data in and out; the web
part (web/gcal.py) does the OAuth and the requests.

Out: the team's calendar (the same events as the calendar link: match days, Premier practice, the team's own
events, practice) goes into the Google calendar the owner picked; changed ones are updated, gone ones deleted.
In: events in that calendar that Nexus didn't put there (for the next IN_DAYS days, with a time) come in as team
events, so everyone can mark if they can play; when they're moved or deleted in Google, they follow."""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta

SCOPE = "https://www.googleapis.com/auth/calendar"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/calendar/v3"
IN_DAYS = 21
MARK = "nexus"                       # extendedProperties.private key on the events Nexus made


def digest(e: dict) -> str:
    return hashlib.sha1(f"{e['title']}|{e['start'].isoformat()}|{e['end'].isoformat()}|{e.get('text', '')}".encode()).hexdigest()[:12]


def body(e: dict, uid_base: str) -> dict:
    """A calendar event (teamcal's {uid, start, end, title, text}, naive local times) as Google wants it."""
    return {"summary": e["title"], "description": e.get("text", ""),
            "start": {"dateTime": e["start"].astimezone().isoformat()}, "end": {"dateTime": e["end"].astimezone().isoformat()},
            "extendedProperties": {"private": {MARK: f"{uid_base}:{e['uid']}"}}}


def plan(evts: list[dict], known: dict[str, dict], now: datetime) -> dict:
    """known: {uid: {"gid", "h"}} from the last sync. -> {create: [evt], update: [(gid, evt)], delete: [(uid, gid)]}
    Past events are left as they are."""
    want = {e["uid"]: e for e in evts if e["end"] >= now}
    out = {"create": [], "update": [], "delete": []}
    for uid, e in want.items():
        k = known.get(uid)
        if k is None:
            out["create"].append(e)
        elif k.get("h") != digest(e):
            out["update"].append((k["gid"], e))
    for uid, k in known.items():
        if uid not in want and k.get("end", "") >= now.isoformat():
            out["delete"].append((uid, k["gid"]))
    return out


def incoming(items: list[dict], maps: list[str] | None = None) -> list[dict]:
    """Google events -> team events ({id, date, time, kind, title, map, minutes, src, gid}); all-day events, cancelled
    ones and the ones Nexus made are left out."""
    out = []
    for it in items or []:
        if it.get("status") == "cancelled" or ((it.get("extendedProperties") or {}).get("private") or {}).get(MARK):
            continue
        st, en = (it.get("start") or {}).get("dateTime"), (it.get("end") or {}).get("dateTime")
        if not st or not it.get("id"):
            continue
        try:
            a = datetime.fromisoformat(st.replace("Z", "+00:00")).astimezone()
            b = datetime.fromisoformat((en or st).replace("Z", "+00:00")).astimezone()
        except ValueError:
            continue
        mins = max(15, min(600, int((b - a).total_seconds() // 60) or 60))
        out.append({"id": "g" + hashlib.sha1(it["id"].encode()).hexdigest()[:7], "date": a.date().isoformat(),
                    "time": a.strftime("%H:%M"), "kind": "other", "title": str(it.get("summary") or "Google Calendar")[:60],
                    "map": "", "minutes": mins, "src": "google", "gid": it["id"]})
    return out


def merge(events: list[dict], pulled: list[dict], today: str) -> list[dict]:
    """The team's events with the pulled ones: earlier pulled ones in the window are replaced (moved or gone in
    Google); the team's own events stay as they are."""
    keep = [e for e in events if e.get("src") != "google" or e.get("date", "") < today]
    return keep + pulled


def window(now: datetime) -> tuple[str, str]:
    a = now.astimezone()
    return a.isoformat(), (a + timedelta(days=IN_DAYS)).isoformat()
