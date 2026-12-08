"""Who can play on which match day (Premier tab › Availability), and who could sub in.

Match days are the days set under "Brief before each match" on the Premier tab. Each player
marks yes / maybe / no for the next two weeks, only for themselves (also the team owner): you are the
team player linked to your account, or the one whose Riot ID is your in-game name (Account, or what you
entered when signing up). For every
day, the planned five come from the "main" draft for that day's map, else the suggested comp;
if one of them can't play, the available players are ranked by how much they play that agent
(and that role)."""
from __future__ import annotations

import json
import re
import secrets
from datetime import date, datetime, timedelta

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from ..stats import roles

STATES = ("yes", "maybe", "no")
DAYS_AHEAD = 14
DEFAULT_DAYS = [3, 5, 6]       # 4.88: Riot's Premier match days (Thu, Sat, Sun) until your own are set
WEEKDAY = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
# 4.88: a Premier week as Riot runs it: practice (the practice queue, the week's map) Wednesday and Friday, matches
# Thursday, Saturday and Sunday; the team can change it (Premier › Brief › Premier days)
PREMIER_WEEK = {2: "practice", 3: "match", 4: "practice", 5: "match", 6: "match"}
EVENT_KINDS = {"scrim": "Scrim", "training": "Training match", "tournament": "Tournament", "other": "Other"}
# 4.91: how long each one is (the calendar view, the calendar feed): a Premier match day ~90 min, the practice
# queue 60, a team event as entered (else 2 h), team practice as set
MATCH_MINUTES, PRACTICE_MINUTES, EVENT_MINUTES = 90, 60, 120
EVENT_LENGTHS = (60, 90, 120, 180, 240)
# the view's filters -> the columns' kinds
SHOW = {"match": "match", "premier": "practice", "scrim": "event", "team": "team"}
SHOW_OF = {v: k for k, v in SHOW.items()}
VIEWS = ("week", "season", "calendar")
MAX_EVENTS = 80


def week_kinds(cfg: dict) -> dict[int, str]:
    """weekday -> "match" | "practice" from the brief settings (premier_days), else Riot's week."""
    pd = cfg.get("premier_days")
    if isinstance(pd, dict):
        return {int(k): v for k, v in pd.items() if str(k).isdigit() and 0 <= int(k) <= 6 and v in ("match", "practice")}
    return dict(PREMIER_WEEK)


def in_season(sched: dict | None, day: str) -> bool | None:
    """Is the day in a Premier week or the playoffs? None if there's no schedule to tell."""
    if not sched or not sched.get("weeks"):
        return None
    m, po = map_on(sched, day)
    return bool(m or po)


def label_of(d: date) -> str:
    return f"{WEEKDAY[d.weekday()]} {d.day:02d}.{d.month:02d}."


def event_days(cfg: dict, sched: dict | None, events: list[dict], today: date | None = None, ahead: int = DAYS_AHEAD,
               playoffs: bool = True, practice: dict | None = None, po_out: bool = False) -> list[dict]:
    """4.88: every Premier day of the coming days (matches, the playoffs, practice-queue days, only inside the stage
    when the schedule is known) and the team's own events (scrims, training matches, tournaments), in order.
    [{day: the key availability is kept under, date, label, kind: match|practice|event, what, time, map, playoffs,
      ours (a match day the team plays: the brief's days, all Premier match days if none are set), title, id, today}]
    A match day keeps the plain date as its key (marks from before 4.88 stay), practice "date#p", an event "date#e<id>".
    4.89: outside the stage (the schedule says so) there are no Premier days at all, not even the ones you ticked;
    playoffs=False leaves the playoff days out. 4.92.1: po_out (the team can't make it any more) keeps them, as
    "Playoffs (not qualified)", so the team can still say who's in.
    4.91: practice ({days, time, minutes}, the team's own practice days) adds those as kind "team" ("date#t"); every
    column has its length in minutes; today is the real today (start can be another day)."""
    real = datetime.now().date()
    today = today or real
    kinds = week_kinds(cfg)
    ours = set(cfg.get("days") or [])
    mtime = cfg.get("time") or "20:00"
    ptime = cfg.get("practice_time") or mtime
    out = []
    for i in range(ahead):
        d = today + timedelta(days=i)
        iso = d.isoformat()
        m, po = map_on(sched, iso)
        season = in_season(sched, iso)
        mine = d.weekday() in ours                            # a day you ticked: a match column in the stage
        if season is False or (po and not playoffs):
            kind = None                                       # 4.89: between stages / playoffs out of reach: none
        else:
            kind = "match" if (po or mine) else kinds.get(d.weekday())
        if kind == "match":
            out.append({"day": iso, "date": iso, "label": label_of(d), "kind": "match",
                        "what": ("Playoffs (not qualified)" if po_out else "Playoffs") if po else "Match", "po_out": bool(po and po_out),
                        "time": mtime, "map": m, "playoffs": po, "ours": (not ours) or mine or po,
                        "title": "", "id": "", "today": d == real, "minutes": MATCH_MINUTES})
        elif kind == "practice" and not po:
            out.append({"day": iso + "#p", "date": iso, "label": label_of(d), "kind": "practice", "what": "Premier practice",
                        "time": ptime, "map": m, "playoffs": False, "ours": False, "title": "", "id": "", "today": d == real,
                        "minutes": PRACTICE_MINUTES})
        if practice and d.weekday() in (practice.get("days") or []):
            out.append({"day": iso + "#t", "date": iso, "label": label_of(d), "kind": "team", "what": "Team practice",
                        "time": practice.get("time") or "19:00", "map": m, "playoffs": False, "ours": False, "title": "",
                        "id": "", "today": d == real, "minutes": int(practice.get("minutes") or 90)})
        for e in events:
            if e.get("date") == iso:
                out.append({"day": f"{iso}#e{e['id']}", "date": iso, "label": label_of(d), "kind": "event",
                            "what": EVENT_KINDS.get(e.get("kind"), "Other"), "time": e.get("time") or "", "map": e.get("map") or None,
                            "playoffs": False, "ours": False, "title": e.get("title") or "", "id": e["id"], "today": d == real,
                            "minutes": int(e.get("minutes") or EVENT_MINUTES)})
    out.sort(key=lambda x: (x["date"], x["time"] or "99", x["kind"] != "match"))
    return out


def clean_event(f, maps: list[str]) -> dict | None:
    """A team event from the form: date (YYYY-MM-DD), time (HH:MM, may be empty), kind, title (≤60), map."""
    try:
        d = date.fromisoformat(str(f.get("date") or ""))
    except ValueError:
        return None
    tm = str(f.get("time") or "")
    if tm and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", tm):
        return None
    kind = f.get("kind") if f.get("kind") in EVENT_KINDS else "other"
    mp = f.get("map") or ""
    try:
        mins = int(f.get("minutes") or EVENT_MINUTES)
    except ValueError:
        mins = EVENT_MINUTES
    return {"date": d.isoformat(), "time": tm, "kind": kind, "title": str(f.get("title") or "").strip()[:60],
            "map": mp if mp in maps else "", "minutes": mins if mins in EVENT_LENGTHS else EVENT_MINUTES}


def map_on(sched: dict | None, day: str) -> tuple[str | None, bool]:
    """(the map played that day, is it the playoffs)."""
    if not sched:
        return None, False
    for w in sched.get("weeks") or []:
        if w["starts"] <= day <= w["ends"]:
            return w["map"], False
    po = sched.get("playoffs") or {}
    if po.get("starts") and po["starts"] <= day <= (po.get("ends") or po["starts"]):
        return None, True
    return None, False


def match_days(weekdays: list[int], sched: dict | None, today: date | None = None, ahead: int = DAYS_AHEAD) -> list[dict]:
    today = today or datetime.now().date()
    wd = weekdays or DEFAULT_DAYS
    out = []
    for i in range(ahead):
        d = today + timedelta(days=i)
        if d.weekday() not in wd:
            continue
        iso = d.isoformat()
        m, po = map_on(sched, iso)
        out.append({"day": iso, "label": f"{WEEKDAY[d.weekday()]} {d.day:02d}.{d.month:02d}.", "map": m, "playoffs": po,
                    "today": i == 0})
    return out


def agent_games(rows: list[dict], agent: str) -> tuple[int, float | None]:
    rs = [r for r in rows if r.get("agent") == agent]
    return len(rs), (sum(r.get("won", 0) for r in rs) / len(rs) if rs else None)


def role_games(rows: list[dict], role: str) -> int:
    return sum(1 for r in rows if roles.role_of(r.get("agent", "")) == role)


def team_role_fits(rows: list[dict]) -> dict[str, int]:
    """5.55: a player's fit (0-100) for each team role (Roles tab), {} with too little round data."""
    from ..stats.teamroles import metrics, scores
    return {r: v["score"] for r, v in scores(metrics(rows)).items()}


def sub_options(agent: str | None, candidates: list[dict], rows_by: dict[int, list[dict]], team_role: str | None = None) -> list[dict]:
    """Rank available players for an open slot: games on that agent first, then on its role; 5.55: and how well
    they fit the team role of the one who can't play (Entry, Lurker, …)."""
    role = roles.role_of(agent) if agent else None
    out = []
    for c in candidates:
        fit = team_role_fits(rows_by.get(c["pid"], [])).get(team_role) if team_role else None
        rows = rows_by.get(c["pid"], [])
        n, wr = agent_games(rows, agent) if agent else (0, None)
        rn = role_games(rows, role) if role else 0
        if agent and n:
            why = f"plays {agent} ({n} games{f', {wr:.0%} won' if wr is not None else ''})"
        elif role and rn:
            why = f"plays {role}s ({rn} games), not {agent}"
        elif agent:
            why = f"hasn't played {agent} or {role}s"
        else:
            why = f"{len(rows)} games"
        out.append({**c, "agent_games": n, "role_games": rn, "why": why, "role_fit": fit,
                    "score": n * 3 + rn + (0.5 if c["state"] == "yes" else 0) + (fit or 0) / 10})
    out.sort(key=lambda x: -x["score"])
    return out


def day_summary(day: dict, members: list[dict], marks: dict, plan: list[dict], rows_by: dict[int, list[dict]]) -> dict:
    """members: [{pid, name, kind}] · plan: [{pid, agent}] (the five planned for that map)."""
    state = {m["pid"]: (marks.get((m["pid"], day["day"])) or {}).get("state") for m in members}
    yes = [m for m in members if state[m["pid"]] == "yes"]
    maybe = [m for m in members if state[m["pid"]] == "maybe"]
    unknown = [m for m in members if state[m["pid"]] is None]
    byid = {m["pid"]: m for m in members}
    planned = {p["pid"] for p in plan}
    out_slots = []
    for p in plan:
        st = state.get(p["pid"])
        if st == "no":
            cands = [{**m, "state": state[m["pid"]]} for m in members
                     if m["pid"] not in planned and state[m["pid"]] in ("yes", "maybe")]
            tr = next((r for r in byid.get(p["pid"], {}).get("roles") or [] if r not in ("IGL", "Operator")), None)
            if tr is None:                                    # 5.55: no role set: the one his games fit best
                fits = team_role_fits(rows_by.get(p["pid"], []))
                tr = max((r for r in fits if r not in ("IGL", "Operator", "Flex")), key=lambda r: fits[r], default=None)
            out_slots.append({"pid": p["pid"], "name": byid.get(p["pid"], {}).get("name", "?"), "agent": p.get("agent"),
                              "team_role": tr, "subs": sub_options(p.get("agent"), cands, rows_by, tr)[:3]})
    n_yes = len(yes)
    level = "ok" if n_yes >= 5 else ("maybe" if n_yes + len(maybe) >= 5 else "short")
    notes = [{"name": m["name"], "note": (marks.get((m["pid"], day["day"])) or {}).get("note")} for m in members
             if (marks.get((m["pid"], day["day"])) or {}).get("note")]
    usual = [m["pid"] for m in members if (marks.get((m["pid"], day["day"])) or {}).get("usual")]
    return {**day, "yes": yes, "maybe": maybe, "unknown": unknown, "no": [m for m in members if state[m["pid"]] == "no"],
            "level": level, "missing": out_slots, "state": state, "notes": notes, "usual": usual}


def summary_line(s: dict) -> str:
    """One line for the brief / Discord."""
    parts = [f"{len(s['yes'])}/5 confirmed"]
    if s["maybe"]:
        parts.append("maybe: " + ", ".join(m["name"] for m in s["maybe"]))
    for slot in s["missing"]:
        sub = slot["subs"][0] if slot["subs"] else None
        parts.append(f"{slot['name']} can't play" + (f" ({slot['agent']})" if slot.get("agent") else "") +
                     (f" → {sub['name']} {sub['why']}" if sub else " → nobody free"))
    if s["unknown"]:
        parts.append("no answer: " + ", ".join(m["name"] for m in s["unknown"]))
    if s.get("notes"):
        parts.append("notes: " + "; ".join(f"{n['name']} {n['note']}" for n in s["notes"]))
    return " · ".join(parts)


def reminder_text(sums: list[dict], ids: dict[int, str], team: str, url: str) -> tuple[str, list[str]]:
    """'No answer yet' message for Discord; mentions those with a Discord ID. -> (text, ids to allow)."""
    lines, ping = [], []
    for s in sums:
        if not s["unknown"]:
            continue
        who = []
        for m in s["unknown"]:
            did = ids.get(m["pid"])
            if did:
                who.append(f"<@{did}>")
                ping.append(did)
            else:
                who.append(m["name"])
        lines.append(f"**{s['label']}**{(' · ' + s['map']) if s.get('map') else ''}: " + ", ".join(who))
    if not lines:
        return "", []
    return (f"**{team}**: who can play? No answer yet:\n" + "\n".join(lines) + f"\nMark your days: {url}", sorted(set(ping)))


def morning_text(s: dict, ids: dict[int, str], team: str, time: str, extra: list[str] | None = None,
                 url: str = "") -> tuple[str, list[str]]:
    """4.85: the match-day ping: when and where, who's playing (who can't, the sub), the ones who haven't answered
    pinged, then extra lines (the boards against opponents, when the brief comes). -> (text, Discord ids to allow)."""
    what = "Playoffs today" if s.get("playoffs") else "Match day today"
    lines = [f"🏆 **{team}: {what}**, {time}" + (f" on **{s['map']}**" if s.get("map") else "")]
    lines.append("**Who's playing:** " + summary_line({**s, "unknown": []}))
    ping, who = [], []
    for m in s.get("unknown") or []:
        did = ids.get(m["pid"])
        if did:
            who.append(f"<@{did}>")
            ping.append(did)
        else:
            who.append(m["name"])
    if who:
        lines.append("**No answer yet:** " + ", ".join(who) + " (can you play? Mark it under Premier › Availability"
                     + (f": {url}" if url else "") + ")")
    lines += extra or []
    return "\n".join(lines)[:1900], sorted(set(ping))


def usual_marks(marks: dict, usual: dict, members: list[dict], days: list[dict]) -> dict:
    """4.92: each player's usual days ("I can always on Thursdays") where they haven't answered: {(pid, day key):
    {state, note, usual: True}} added to marks (a real answer always wins). usual: {pid: {weekday: state}}."""
    out = dict(marks)
    for d in days:
        wd = str(date.fromisoformat(d["date"] if "date" in d else d["day"][:10]).weekday())
        for m in members:
            st = (usual.get(str(m["pid"])) or {}).get(wd)
            if st in STATES and (m["pid"], d["day"]) not in out:
                out[(m["pid"], d["day"])] = {"state": st, "note": "", "usual": True}
    return out


def find_me(members: list[dict], user_id: int, ingame: str) -> int | None:
    """Which team player you are: the one linked to your account, else the one whose Riot ID (Name#TAG) is your
    in-game name. None if neither."""
    for m in members:
        if m.get("user_id") == user_id:
            return m["pid"]
    want = (ingame or "").strip().lower()
    if want:
        for m in members:
            if m.get("riot_id", "").lower() == want:
                return m["pid"]
    return None


def register(app, store, get_team, h: dict):
    """h: brief_cfg(t), schedule_for(t), team_context(t), build(t). Returns summary_for(t, day) -> dict | None."""

    def members_of(t) -> tuple[list[dict], dict]:
        c = h["team_context"](t)
        ms = [{"pid": m["pid"], "name": c["byid"][m["pid"]].name, "riot_id": c["byid"][m["pid"]].riot_id,
               "kind": m.get("kind", "sub"), "user_id": m.get("user_id"), "roles": m.get("roles") or [],
               "discord_id": str(m.get("discord_id") or "")}
              for m in c["members"] if m.get("kind") in ("starter", "sub")]
        ms.sort(key=lambda m: (m["kind"] != "starter", m["name"].lower()))
        return ms, c["rows_by"]

    def plan_for(t, map_name: str | None, members: list[dict]) -> tuple[list[dict], str]:
        names = {m["name"]: m["pid"] for m in members}
        pids = {m["pid"] for m in members}
        if map_name:
            main = [d for d in store.drafts(t.id, map_name) if (d["data"] or {}).get("status") == "main"]
            if main:
                slots = [s for s in main[0]["data"].get("slots", []) if s.get("pid") in pids]
                if slots:
                    return [{"pid": s["pid"], "agent": s.get("agent") or None} for s in slots], f"draft “{main[0]['name']}”"
            try:
                comp = next((c for c in (h["build"](t)["comps"].get(map_name) or []) if c.get("ok")), None)
            except Exception:
                comp = None
            if comp:
                return [{"pid": names[pk["player"]], "agent": pk["agent"]} for pk in comp["picks"] if pk["player"] in names], "suggested comp"
        return [{"pid": m["pid"], "agent": None} for m in members if m["kind"] == "starter"], "starters"

    def schedule(t):
        try:
            return h["schedule_for"](t)
        except Exception:
            return None

    def summaries(t, days: list[dict]) -> tuple[list[dict], list[dict], dict]:
        members, rows_by = members_of(t)
        marks = usual_marks(store.availability(t.id, [d["day"] for d in days]), usual_of(t), members, days)
        plans: dict = {}
        out = []
        for d in days:
            if d["map"] not in plans:
                plans[d["map"]] = plan_for(t, d["map"], members)
            plan, src = plans[d["map"]]
            s = day_summary(d, members, marks, plan, rows_by)
            s["plan_source"] = src
            s["plan"] = [{"name": next((m["name"] for m in members if m["pid"] == p["pid"]), "?"), "agent": p["agent"]} for p in plan]
            out.append(s)
        return out, members, marks

    def usual_of(t) -> dict:
        u = t.sync_info.get("usual")
        return u if isinstance(u, dict) else {}

    def events_of(t) -> list[dict]:
        return [e for e in t.sync_info.get("events") or [] if isinstance(e, dict) and e.get("id") and e.get("date")]

    def chance_of(t, sched) -> dict | None:
        """4.89: can the team still make the playoffs (stats/premier_schedule.playoff_chance)?"""
        from ..stats.premier_schedule import playoff_chance
        pts = ((t.premier_info or {}).get("placement") or {}).get("points")
        return playoff_chance(pts, sched, datetime.now().date().isoformat())

    def view_of() -> dict:
        """4.91: the view and filters from the address (?view=, ?show=, ?w=), else the ones you used last (kept in
        your account's settings), else the week with everything."""
        try:
            prefs = json.loads(g.user.prefs or "{}")
        except ValueError:
            prefs = {}
        saved = prefs.get("avail") if isinstance(prefs.get("avail"), dict) else {}
        a = request.args
        view = a.get("view") if a.get("view") in VIEWS else (saved.get("view") if saved.get("view") in VIEWS else "week")
        if "show" in a:
            show = [k for k in SHOW if k in a.get("show", "").split(",")]
        else:
            show = [k for k in SHOW if k in (saved.get("show") or list(SHOW))]
        try:
            w = max(-8, min(26, int(a.get("w", 0))))
        except ValueError:
            w = 0
        new = {"view": view, "show": show}
        if ("view" in a or "show" in a) and new != {"view": saved.get("view"), "show": saved.get("show")}:
            prefs["avail"] = new
            store.update_user(g.user.id, prefs=json.dumps(prefs))
        return {**new, "w": w, "links": {k: ",".join(x for x in SHOW if (x in show) != (x == k)) for k in SHOW}}

    def week_view(monday: date, sums: list[dict]) -> list[dict]:
        """The 7 days of the week, each with its columns (summaries) in order: [{date, label, today, cols}]."""
        out = []
        for i in range(7):
            d = monday + timedelta(days=i)
            out.append({"date": d.isoformat(), "label": label_of(d), "wd": WEEKDAY[d.weekday()], "num": d.day,
                        "today": d == datetime.now().date(), "cols": [s for s in sums if s["date"] == d.isoformat()]})
        return out

    def season_of(t, show: list[str]) -> dict:
        """4.91: the stage week by week (Monday to Sunday) and, after it, the weeks of the break that have your own
        events (up to 6 weeks on): {rows: [{title, sub, current, past, cells: [[columns of that weekday]]}], cols}."""
        from ..stats.premier_schedule import stage_end
        sched = schedule(t)
        today = datetime.now().date()
        weeks = (sched or {}).get("weeks") or []
        if weeks:
            first = date.fromisoformat(weeks[0]["starts"])
            last = date.fromisoformat(stage_end(sched) or weeks[-1]["ends"])
        else:
            first = last = today
        start = first - timedelta(days=first.weekday())
        end = max(last, today) + timedelta(weeks=6)
        end = end - timedelta(days=end.weekday()) + timedelta(days=6)
        cols = [c for c in columns(t, start, (end - start).days + 1) if SHOW_OF.get(c["kind"]) in show]
        rows = []
        m = start
        while m <= end:
            sun = m + timedelta(days=6)
            wk = next((w for w in weeks if m.isoformat() <= w["starts"] <= sun.isoformat()), None)
            po = (sched or {}).get("playoffs") or {}
            in_stage = m <= last
            cells = [[c for c in cols if c["date"] == (m + timedelta(days=i)).isoformat()] for i in range(7)]
            if in_stage or any(cells):
                title = (f"Week {wk['week']} · {wk['map']}" if wk else
                         ("Playoffs" if po.get("starts") and m.isoformat() <= po["starts"] <= sun.isoformat() else "Premier break"))
                rows.append({"title": title, "sub": f"{m.day:02d}.{m.month:02d}. – {sun.day:02d}.{sun.month:02d}.",
                             "current": m <= today <= sun, "past": sun < today, "cells": cells,
                             "w": (m - (today - timedelta(days=today.weekday()))).days // 7})
            m += timedelta(weeks=1)
        return {"rows": rows, "cols": cols, "first": first.isoformat() if weeks else "", "last": last.isoformat() if weeks else ""}

    def calendar_grid(week: list[dict] | None, members: list[dict]) -> dict | None:
        """4.91: the week as blocks on a 24-hour grid: per day [{top, height (in % of the day), col (the summary),
        lane, lanes}] (blocks at the same time sit side by side), and the data the side panel shows."""
        if not week:
            return None
        days = []
        for d in week:
            blocks = []
            for s in d["cols"]:
                try:
                    hh, mm = (int(x) for x in (s.get("time") or "").split(":"))
                except ValueError:
                    hh, mm = 0, 0
                start = hh * 60 + mm
                mins = int(s.get("minutes") or 60)
                blocks.append({"s": s, "start": start, "end": min(24 * 60, start + mins), "untimed": not s.get("time")})
            blocks.sort(key=lambda b: (b["start"], -b["end"]))
            lanes: list[int] = []
            for b in blocks:                                  # side by side when they overlap
                lane = next((i for i, e in enumerate(lanes) if e <= b["start"]), None)
                if lane is None:
                    lanes.append(b["end"])
                    lane = len(lanes) - 1
                else:
                    lanes[lane] = b["end"]
                b["lane"] = lane
            for b in blocks:
                b["lanes"] = max(1, len(lanes))
                b["top"] = round(b["start"] / 14.4, 3)
                b["height"] = round(max(25, b["end"] - b["start"]) / 14.4, 3)
            days.append({**d, "blocks": blocks})
        names = {m["pid"]: m["name"] for m in members}
        panel = {s["day"]: {"label": s["label"], "what": s["what"], "time": s.get("time") or "", "title": s.get("title") or "",
                            "map": s.get("map") or "", "minutes": s.get("minutes") or 60, "kind": s["kind"],
                            "states": {str(pid): st or "" for pid, st in s["state"].items()}, "yes": len(s["yes"])}
                 for d in week for s in d["cols"]}
        now = datetime.now()
        return {"days": days, "panel": panel, "names": names, "now": round((now.hour * 60 + now.minute) / 14.4, 3)}

    def stage_of(t) -> dict:
        """4.89: {end (the stage's last day, label), ends_soon (within the two weeks shown), in_break, next (the next
        stage's first day, label, if the schedule has it), chance (playoff_chance)}."""
        from ..stats.premier_schedule import stage_end
        sched = schedule(t)
        today = datetime.now().date()
        end = stage_end(sched)
        first = ((sched or {}).get("weeks") or [{}])[0].get("starts", "")
        out = {"end": end, "end_label": label_of(date.fromisoformat(end)) if end else "", "chance": chance_of(t, sched),
               "in_break": bool(end) and (today.isoformat() > end or (first and today.isoformat() < first)),
               "ends_soon": bool(end) and today.isoformat() <= end < (today + timedelta(days=DAYS_AHEAD)).isoformat(),
               "next": first if first and first > today.isoformat() else "", "next_label": "", "next_map": ""}
        if out["next"]:
            out["next_label"] = label_of(date.fromisoformat(first))
            out["next_map"] = sched["weeks"][0].get("map") or ""
        return out

    def columns(t, start: date | None = None, ahead: int = DAYS_AHEAD) -> list[dict]:
        """4.88: every Premier day and team event from start (today) on (event_days). 4.89: without the playoff days
        when the team can't make it any more."""
        sched = schedule(t)
        ch = chance_of(t, sched)
        pc = app.extensions["nexus"].get("practice_cfg")       # 4.91: the team's practice days, once set
        practice = pc(t) if pc and t.sync_info.get("practice") else None
        return event_days(h["brief_cfg"](t), sched, events_of(t), start, ahead, po_out=bool(ch and ch["out"]),
                          practice=practice)

    def summary_for(t, day: date | None = None) -> dict | None:
        """The summary for one day (today by default), if it's one of your match days."""
        day = day or datetime.now().date()
        cfg = h["brief_cfg"](t)
        if day.weekday() not in (cfg.get("days") or DEFAULT_DAYS):
            return None
        sched = schedule(t)
        if in_season(sched, day.isoformat()) is False:        # 4.89: no match day between two stages
            return None
        m, po = map_on(sched, day.isoformat())
        d = {"day": day.isoformat(), "label": f"{WEEKDAY[day.weekday()]} {day.day:02d}.{day.month:02d}.", "map": m, "playoffs": po, "today": True}
        return summaries(t, [d])[0][0]

    def next_summary(t) -> dict | None:
        days = [d for d in columns(t) if d["kind"] == "match" and d["ours"]]
        return summaries(t, days[:1])[0][0] if days else None

    def me(members: list[dict]) -> int | None:
        return find_me(members, g.user.id, g.user.display_name or "")

    @app.get("/teams/<int:tid>/premier/availability")
    def team_availability(tid: int):
        t = get_team(tid)
        cfg = h["brief_cfg"](t)
        v = view_of()                                         # 4.91: week (default), season or calendar, and filters
        today = datetime.now().date()
        monday = today - timedelta(days=today.weekday()) + timedelta(weeks=v["w"])
        if v["view"] == "season":
            season = season_of(t, v["show"])
            days = [c for c in season["cols"] if c["date"] >= today.isoformat()]
        else:
            season = None
            days = [c for c in columns(t, monday, 7) if SHOW_OF.get(c["kind"]) in v["show"]]
        stage = stage_of(t)                                   # 4.89: the stage's end, the break, the playoffs
        sums, members, marks = summaries(t, days)
        week = week_view(monday, sums) if v["view"] != "season" else None
        my = me(members)
        members = sorted(members, key=lambda m: m["pid"] != my)          # your row first
        notes = {f"{pid}|{day}": v["note"] for (pid, day), v in marks.items() if v.get("note")}
        cal = app.extensions["nexus"].get("cal_url")
        played, loose = played_of(t)                          # 4.90: custom games found, by event
        rem = app.extensions["nexus"].get("reminders_page")    # 4.92: the team's reminders
        usual = usual_of(t).get(str(my)) or {} if my is not None else {}
        return render_template("premier_availability.html", played=played, loose=loose, v=v, week=week, season=season,
                               cal_grid=calendar_grid(week, members) if v["view"] == "calendar" else None,
                               week_label=f"{monday.day:02d}.{monday.month:02d}. – {(monday + timedelta(days=6)).day:02d}.{(monday + timedelta(days=6)).month:02d}.",
                               lengths=EVENT_LENGTHS, t=t, tab="premier", tab2="availability", premier_status=None,
                               pi=t.premier_info, days=days, sums=sums, members=members, me=my, notes=notes,
                               days_set=bool(cfg.get("days")), weekday=WEEKDAY, kinds=EVENT_KINDS, maps=list(t.map_list),
                               events=sorted(events_of(t), key=lambda e: (e["date"], e.get("time") or "")),
                               today=datetime.now().date().isoformat(), cal=cal(t) if cal else "", stage=stage,
                               save_url=f"/api/teams/{tid}/availability", discord=t.discord_info,
                               usual=usual, reminders=rem(t) if rem else None)

    def played_of(t) -> tuple[list[dict], list[dict]]:
        """4.90: the events of the last 30 days with the team's custom games played on their day, and the custom
        games on days without an event. ([{event…, games: [...]}], [games])"""
        ext = app.extensions["nexus"]
        try:
            games = ext["team_customs"](t, ext["member_puuids"](t)) if ext.get("team_customs") and ext.get("member_puuids") else []
        except Exception:
            app.logger.exception("custom games of a team")
            games = []
        today = datetime.now().date()
        cut = (today - timedelta(days=30)).isoformat()
        evs = [e for e in events_of(t) if cut <= e["date"] <= today.isoformat()]
        used: set[str] = set()
        played = []
        for e in sorted(evs, key=lambda e: (e["date"], e.get("time") or ""), reverse=True):
            gs = [x for x in games if x["day"] == e["date"] and x["match_id"] not in used]
            used |= {x["match_id"] for x in gs}
            played.append({**e, "games": gs})
        return played, [x for x in games if x["match_id"] not in used]

    @app.post("/teams/<int:tid>/premier/events")
    def team_event_add(tid: int):
        """4.88: a scrim, training match or tournament: a column in availability, the week ahead and the calendar.
        Anyone in the team can add one; the owner or whoever added it can take it away."""
        t = get_team(tid)
        f = request.form
        if f.get("delete"):
            evs = events_of(t)
            e = next((x for x in evs if x["id"] == f.get("delete")), None)
            if e is None or not (g.team_owner or e.get("by") == g.user.id):
                abort(403)
            info = t.sync_info
            info["events"] = [x for x in evs if x["id"] != e["id"]]
            store.update_team(tid, sync=info)
            flash("Event removed.", "ok")
            return redirect(url_for("team_availability", tid=tid) + "#events")
        e = clean_event(f, list(t.map_list))
        if e is None:
            flash("That needs a date (and a time like 19:30, or none).", "error")
            return redirect(url_for("team_availability", tid=tid) + "#events")
        cut = (datetime.now().date() - timedelta(days=30)).isoformat()
        evs = [x for x in events_of(t) if x["date"] >= cut]
        if len(evs) >= MAX_EVENTS:
            flash(f"That's {MAX_EVENTS} events already: remove some first.", "error")
            return redirect(url_for("team_availability", tid=tid) + "#events")
        e.update(id=secrets.token_hex(4), by=g.user.id)
        info = t.sync_info
        info["events"] = evs + [e]
        store.update_team(tid, sync=info)
        flash(f"{EVENT_KINDS[e['kind']]} on {label_of(date.fromisoformat(e['date']))} added: everyone can mark if they can play.", "ok")
        return redirect(url_for("team_availability", tid=tid))

    @app.post("/teams/<int:tid>/premier/availability/usual")
    def team_availability_usual(tid: int):
        """4.92: your usual days: what you are on each weekday unless you mark that day yourself."""
        t = get_team(tid)
        members, _ = members_of(t)
        pid = me(members)
        if pid is None:
            flash("Nexus doesn't know which player you are: set your in-game name (Name#TAG) under Account.", "error")
            return redirect(url_for("team_availability", tid=tid))
        mine = {str(i): request.form.get(f"u_{i}") for i in range(7) if request.form.get(f"u_{i}") in STATES}
        info = t.sync_info
        usual = usual_of(t)
        if mine:
            usual[str(pid)] = mine
        else:
            usual.pop(str(pid), None)
        info["usual"] = usual
        store.update_team(tid, sync=info)
        flash("Your usual days are saved: they count wherever you haven't answered yourself." if mine else
              "Usual days cleared.", "ok")
        return redirect(url_for("team_availability", tid=tid) + "#usual")

    # ------------------------------------------------------------------ 5.89: the weekly ask, Sundays from 18:00
    def poll_tick(now: datetime | None = None) -> list[int]:
        """Who can play this coming week: the same message as "remind" (with Yes / Maybe / No buttons through the bot),
        once a week, for the days nobody answered yet."""
        from ..discord import post as dpost
        now = now or datetime.now()
        if now.weekday() != 6 or now.hour < 18:
            return []
        wk = list(now.date().isocalendar()[:2])
        ext = app.extensions["nexus"]
        done = []
        for t in store.all_teams():
            info = t.sync_info
            url = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
            bot = bool(ext.get("discord_ready") and ext["discord_ready"](t))
            if (not url and not bot) or "poll" in (info.get("posts_off") or []) or info.get("poll_week") == wk:
                continue
            try:
                days = columns(t)[:7]
                sums, members, _ = summaries(t, days)
                with app.test_request_context():
                    link = url_for("team_availability", tid=t.id, _external=True)
                text, ping = reminder_text(sums, {m["pid"]: m["discord_id"] for m in members if m["discord_id"]}, t.name, link)
                if text:
                    text = "🗓 **Who can play this week?**\n" + text
                    if bot:
                        from ..discordbot import buttons
                        rows = [buttons(t.id, s["day"], f"{s.get('what') or ''} {s.get('label') or ''}".strip())
                                for s in sums if s["unknown"]][:5]
                        ext["discord_send"](t, text, rows, mentions=ping)
                    else:
                        dpost(url, text, mentions=ping)
                info["poll_week"] = wk
                store.update_team(t.id, sync=info)
                done.append(t.id)
            except Exception:                                 # noqa: BLE001
                app.logger.exception("weekly availability ask")
        return done
    ext_ = app.extensions["nexus"]
    ext_.setdefault("ticks", []).append(poll_tick)
    ext_["poll_tick"] = poll_tick

    @app.post("/teams/<int:tid>/premier/availability/remind")
    def team_availability_remind(tid: int):
        """Post 'no answer yet' to Discord (pings players whose Discord ID is set)."""
        from ..discord import post as dpost
        t = get_team(tid)
        url = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
        ext = app.extensions["nexus"]
        bot = bool(ext.get("discord_ready") and ext["discord_ready"](t))
        if not url and not bot:
            flash("Add a Discord webhook or the Discord bot under the team's ⚙ Settings first.", "error")
            return redirect(url_for("team_availability", tid=tid))
        days = columns(t)[:6]                                 # 4.88: the next Premier days and events
        sums, members, _ = summaries(t, days)
        text, ping = reminder_text(sums, {m["pid"]: m["discord_id"] for m in members if m["discord_id"]}, t.name,
                                   url_for("team_availability", tid=tid, _external=True))
        if not text:
            flash("Everyone has answered for the next match days.", "ok")
            return redirect(url_for("team_availability", tid=tid))
        try:
            if bot:                                           # 5.6: through the bot, with Yes / Maybe / No for each day
                from ..discordbot import buttons
                rows = [buttons(t.id, s["day"], f"{s.get('what') or ''} {s.get('label') or ''}".strip())
                        for s in sums if s["unknown"]][:5]
                ext["discord_send"](t, text, rows, mentions=ping)
            else:
                dpost(url, text, mentions=ping)
            flash("Posted the reminder to Discord" + (f" ({len(ping)} pinged)." if ping else "."), "ok")
        except Exception as e:
            flash(f"Discord: {e}", "error")
        return redirect(url_for("team_availability", tid=tid))

    @app.post("/teams/<int:tid>/premier/availability/discord-ids")
    def team_discord_ids(tid: int):
        """Discord user IDs, so the reminder can ping people (Discord: Settings › Advanced › Developer Mode,
        then right-click a user › Copy User ID)."""
        t = get_team(tid, manage=True)
        ms = []
        for m in t.member_list:
            v = request.form.get(f"did_{m['pid']}", "").strip()
            m = dict(m)
            if v.isdigit() and 15 <= len(v) <= 21:
                m["discord_id"] = v
            elif v == "":
                m.pop("discord_id", None)
            ms.append(m)
        store.update_team(tid, members=ms)
        flash("Discord IDs saved.", "ok")
        return redirect(url_for("team_availability", tid=tid) + "#discord-ids")

    @app.post("/api/teams/<int:tid>/availability")
    def team_availability_save(tid: int):
        t = get_team(tid)
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="expected JSON"), 400
        raw = str(body.get("day") or "")                      # 4.88: "YYYY-MM-DD", "…#p" (practice) or "…#e<id>" (event)
        mk = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(#p|#t|#e[0-9a-f]{8})?", raw)
        try:
            day = date.fromisoformat(mk.group(1)).isoformat() + (mk.group(2) or "") if mk else None
        except ValueError:
            day = None
        if day is None:
            return jsonify(error="bad day"), 400
        members, _ = members_of(t)
        pid = me(members)                    # always your own row, whatever the page sends
        if pid is None:
            return jsonify(error="Nexus doesn't know which player you are: set your in-game name (Name#TAG) under Account"), 403
        if body.get("pid") not in (None, pid) and str(body.get("pid")) != str(pid):
            return jsonify(error="you can only set your own days"), 403
        state = body.get("state")
        note = str(body.get("note") or "").strip()[:80]
        store.set_availability(tid, pid, day, state if state in STATES else "", note, g.user.id)
        store.prune_availability((datetime.now().date() - timedelta(days=30)).isoformat())
        return jsonify(ok=True)

    def days_of(t, days: list[date]) -> dict[str, list[dict]]:
        """4.82: the summaries of the given days, by ISO day (one pass for the week ahead). 4.88: a list per day: the
        match (your match days) first, then Premier practice and your events, each with who can play."""
        if not days:
            return {}
        cols = [c for c in columns(t, min(days), (max(days) - min(days)).days + 1)
                if c["date"] in {d.isoformat() for d in days} and (c["kind"] != "match" or c["ours"]) and c["kind"] != "team"]
        out: dict[str, list[dict]] = {}
        for s in (summaries(t, cols)[0] if cols else []):
            out.setdefault(s["date"], []).append(s)
        return out

    def ping_of(t, day: date) -> tuple[dict | None, dict[int, str]]:
        """4.85: the day's summary (None if it's no match day) and the players' Discord ids."""
        members, _ = members_of(t)
        return summary_for(t, day), {m["pid"]: m["discord_id"] for m in members if m.get("discord_id")}

    def map_fn(t):
        """4.86: day -> (map, playoffs) from the Premier schedule (read once)."""
        sched = schedule(t)
        return lambda day: map_on(sched, day.isoformat())

    app.extensions["nexus"]["match_map"] = map_fn
    app.extensions["nexus"]["days_of"] = days_of                  # 5.53: today for the API
    app.extensions["nexus"]["avail_cols"] = columns
    app.extensions["nexus"]["avail_ping"] = ping_of
    app.extensions["nexus"]["avail_days"] = days_of
    app.extensions["nexus"]["avail_line"] = summary_line
    app.extensions["nexus"]["avail_sums"] = summaries                 # 4.92: for the reminders
    app.extensions["nexus"]["avail_members"] = members_of
    return summary_for, next_summary
