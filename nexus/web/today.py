"""Practice › Today (4.38): what to do today on one page, for one player: the warm-up, a skill session, map prep
when the team plays this week, the quiz, this week's focus, and the way to every practice tool."""
from __future__ import annotations

from datetime import date as dt_date

from flask import abort, g, redirect, render_template, request, url_for

from ..stats import aimweek as aw
from .aim import _read


def register(app, store, sr, view_profile) -> None:
    @app.get("/profiles/<int:pid>/today")
    def today(pid: int):
        p, can_edit = view_profile(pid)
        ext = app.extensions["nexus"]
        runs = _read(sr.games(pid).path.parent / "trainer.json", {}).get("runs", [])
        week = aw.report(runs)
        warm = ext["aim_today"](pid, g.user.id) if "aim_today" in ext else {"warm": None, "done": False}
        prep = []                                       # this week's map of every team this player is in
        for t in store.teams_for_user(g.user.id):
            if not any(m["pid"] == pid for m in t.member_list):
                continue
            m = ext["week_map"](t) if "week_map" in ext and t.premier_info.get("tag") else None
            week = bool(m)
            m = m or (list(t.map_list)[0] if t.map_list else None)
            if m and m not in [x["map"] for x in prep]:
                prep.append({"map": m, "team": t.name, "week": week,
                             "url": url_for("aim_prep", pid=pid, map=m)})                # 4.94: on the real map
        try:
            q = sr.read_quiz(pid)
            played = {r.get("created") for r in q.get("results") or []}
            quiz_n = len(q.get("questions") or []) if q.get("questions") and q.get("created") not in played else 0
        except Exception:
            quiz_n = 0
        own = sr.read_own_focus(pid)
        tools = [("trainer", "Aim trainer", "100+ scenarios, skill sessions, your own"), ("callouts", "Callouts", "every map's callouts"),
                 ("maps3d", "3D maps", "walk the maps"), ("sound_trainer", "Sound", "where a sound comes from"),
                 ("habits", "Habits", "what your matches keep showing"), ("ask_coach", "Ask the coach", "anything about your games")]
        st = ext["practice_streak"](pid) if "practice_streak" in ext else None     # 4.95
        lists = []                                     # 5.67: the coach's playlists for this player
        for t in store.teams_for_user(g.user.id):
            if not any(m["pid"] == pid for m in t.member_list):
                continue
            for pl in t.sync_info.get("playlists") or []:
                if pl.get("for") in (0, pid) and "playlist_url" in ext:
                    url, n = ext["playlist_url"](pid, pl.get("items") or [])
                    lists.append({"name": pl.get("name"), "team": t.name, "by": pl.get("by", ""), "url": url, "n": n})
        from .. import docstore
        from ..stats import aimtarget
        from ..stats import trainer as _tr
        aim_targets = aimtarget.targets(_read(sr.games(pid).path.parent / "trainer.json", {}).get("runs") or [],
                                        {k: v["name"] for k, v in _tr.SCENARIOS.items()})          # 5.75
        wl = docstore.read(sr.games(pid).path.parent / "wellness.json", {}) or {}         # 5.71: the opt-in sleep log
        sleep = {"on": bool(wl.get("on")), "today": (wl.get("sleep") or {}).get(dt_date.today().isoformat())}
        return render_template("today.html", p=p, active_pid=pid, week=week, warm=warm, prep=prep, quiz_n=quiz_n, own=own,
                               tools=tools, can_edit=can_edit, streak=st, playlists=lists, sleep=sleep, aim_targets=aim_targets,
                               kudos=ext["kudos_for"](pid) if "kudos_for" in ext else [])                # 5.82

    @app.post("/profiles/<int:pid>/today/sleep")
    def today_sleep(pid: int):
        """5.71: log last night's sleep (opt-in): Progress shows your games by the sleep before them."""
        from .. import docstore
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        path = sr.games(pid).path.parent / "wellness.json"
        wl = docstore.read(path, {}) or {}
        act = request.form.get("act")
        if act in ("on", "off"):
            wl["on"] = act == "on"
            if act == "off":
                wl["sleep"] = {}                       # off: forget what was logged
        elif act == "log" and wl.get("on"):
            try:
                h = float(request.form.get("hours", "").replace(",", "."))
            except ValueError:
                abort(400)
            if not 0 <= h <= 16:
                abort(400)
            sl = dict(wl.get("sleep") or {})
            sl[dt_date.today().isoformat()] = round(h, 1)
            wl["sleep"] = dict(sorted(sl.items())[-400:])
        else:
            abort(400)
        docstore.write(path, wl)
        return redirect(url_for("today", pid=pid) + "#sleep")
