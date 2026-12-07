"""5.48: personal access tokens: read-only keys for your own scripts (Home Assistant, a stream overlay, a Discord bot of
your own). Made and deleted under Account › Access tokens; a token is shown once (only its hash is kept) and stops
working when the password changes, like the Windows app's keys.

A script sends `Authorization: Bearer nx_…` to /api/v1/… (only GET; web/__init__.py load_user checks the token):

- /api/v1/me                        your account, your players and your teams
- /api/v1/teams/<tid>/next-match    the team's next Premier match day (map, time, who's in)
- /api/v1/players/<pid>/report      the player's newest finished report (map, score, link)
- /api/v1/players/<pid>/aim         the player's drills this week against last week
5.53:
- /api/v1/teams/<tid>/online        who of the team is online, and a review planned today
- /api/v1/teams/<tid>/today         today on the team's calendar (practice, match, events) with who's in
- /api/v1/daily                     today's range challenge (map, gun) and the table of your teams
A token can be for one player or one team only (its scope); at most API_RATE requests a minute (web/__init__.py).
"""
from __future__ import annotations

from flask import abort, flash, g, jsonify, make_response, redirect, render_template, request, url_for

from .security import record


def register(app, store) -> None:
    def scope() -> str:
        return getattr(g, "api_scope", "") or ""

    def scope_ok_player(pid: int) -> bool:
        s = scope()
        if not s:
            return True
        if s == f"p:{pid}":
            return True
        if s.startswith("t:"):
            t = store.team(int(s[2:]))
            return t is not None and any(m.get("pid") == pid for m in t.member_list)
        return False

    def view_profile(pid: int):
        if not scope_ok_player(pid):
            abort(404)
        return app.extensions["nexus"]["view_profile"](pid)

    def team_of(tid: int):
        if scope() and scope() != f"t:{tid}":
            abort(404)
        t = store.team(tid)
        if t is None or not (t.owner_id == g.user.id or store.has_team_access(tid, g.user.id)):
            abort(404)
        return t

    # ------------------------------------------------------------------ Account › Access tokens
    @app.post("/account/tokens")
    def api_token_add():
        if getattr(g, "api_token", False):
            abort(405)
        name = (request.form.get("name") or "").strip()[:60] or "Script"
        sc = request.form.get("scope", "")                  # 5.53: one of your players or teams, or everything
        ok = {f"p:{p.id}" for p in store.profiles(g.user.id)} | {f"t:{t.id}" for t in store.teams_for_user(g.user.id)}
        token = store.add_api_token(g.user.id, name, sc if sc in ok else "")
        if token is None:
            flash(f"At most {store.API_TOKENS_MAX} access tokens: delete one you don't use first.", "error")
            return redirect(url_for("account") + "#tokens")
        record(store, "api_token_added", g.user, detail=name)
        r = make_response(render_template("api_token_new.html", token=token, name=name,
                                          base=request.host_url.rstrip("/"), players=store.profiles(g.user.id),
                                          teams=store.teams_for_user(g.user.id)))
        r.headers["Cache-Control"] = "no-store"             # the token is on this page once
        return r

    @app.post("/account/tokens/<int:token_id>/delete")
    def api_token_delete(token_id: int):
        if store.delete_api_token(g.user.id, token_id):
            flash("Access token deleted: scripts using it get no answer any more.", "ok")
        return redirect(url_for("account") + "#tokens")

    # ------------------------------------------------------------------ the read-only API
    @app.post("/account/logout-everywhere")
    def logout_everywhere():
        """5.53: every other session, the Windows app's keys and the access tokens stop; this one stays logged in."""
        from flask import session
        if getattr(g, "api_token", False):
            abort(405)
        session["sk"] = store.rotate_session_key(g.user.id)
        record(store, "logout_everywhere", g.user)
        flash("Logged out everywhere else. The Nexus app and your access tokens need a new login or token.", "ok")
        return redirect(url_for("account"))

    @app.get("/api/v1/me")
    def api_v1_me():
        u = g.user
        s = scope()
        players = [p for p in store.profiles(u.id) if scope_ok_player(p.id)]
        teams = [t for t in store.teams_for_user(u.id) if not s or s == f"t:{t.id}"]
        if s.startswith("t:"):                               # a team token sees the team's players
            t = store.team(int(s[2:]))
            have = {p.id for p in players}
            players += [p for p in (store.profile(m.get("pid")) for m in (t.member_list if t else [])) if p and p.id not in have]
        return jsonify(user=u.display_name or u.username, scope=s or "everything",
                       players=[{"id": p.id, "name": p.name, "riot_id": p.riot_id} for p in players],
                       teams=[{"id": t.id, "name": t.name} for t in teams])

    @app.get("/api/v1/teams/<int:tid>/online")
    def api_v1_online(tid: int):
        t = team_of(tid)
        from .online import team_online
        people = team_online(store, t, g.user)
        plan = app.extensions["nexus"].get("review_plan")
        return jsonify(team=t.name, online=[p["name"] for p in people if p["online"]],
                       people=[{"name": p["name"], "plays": p["plays"], "online": p["online"], "playing": p.get("playing", False)}
                               for p in people],
                       review=plan(t) if plan else None)

    @app.get("/api/v1/teams/<int:tid>/today")
    def api_v1_today(tid: int):
        """Today on the team's calendar: the match, Premier practice and the team's events, with who's in."""
        import datetime as _dt
        t = team_of(tid)
        days = app.extensions["nexus"].get("days_of")
        items = (days(t, [_dt.date.today()]) if days else {}).get(_dt.date.today().isoformat(), [])
        return jsonify(team=t.name, day=_dt.date.today().isoformat(), items=[
            {"kind": x.get("kind"), "label": x.get("label"), "time": x.get("time"), "map": x.get("map"),
             "yes": [m["name"] for m in x.get("yes", [])], "maybe": [m["name"] for m in x.get("maybe", [])],
             "no": [m["name"] for m in x.get("no", [])], "no_answer": [m["name"] for m in x.get("unknown", [])]}
            for x in items])

    @app.get("/api/v1/daily")
    def api_v1_daily():
        """Today's range challenge and the best session of each player of your teams (or of the token's)."""
        import datetime as _dt
        from ..stats import drills as dr
        ext = app.extensions["nexus"]
        maps = ext.get("map_matches", dict)()
        dy = dr.daily(maps, _dt.date.today())
        if dy is None:
            return jsonify(daily=None)
        s = scope()
        if s.startswith("t:"):
            t = store.team(int(s[2:]))
            pids = {m.get("pid") for m in (t.member_list if t else []) if m.get("pid")}
        elif s.startswith("p:"):
            pids = {int(s[2:])}
        else:
            pids = {p.id for p in store.profiles(g.user.id)}
            for t in store.teams_for_user(g.user.id):
                pids |= {m.get("pid") for m in t.member_list if m.get("pid") and m.get("kind") != "removed"}
        rows = ext["daily_rows"](pids, _dt.date.today()) if ext.get("daily_rows") else []
        return jsonify(daily={"day": dy["day"], "map": dy["map"], "gun": dy["gun"],
                              "table": [{"name": r["name"], "kills": r["kills"], "deaths": r["deaths"], "ttk": r["ttk"]} for r in rows]})

    @app.get("/api/v1/teams/<int:tid>/next-match")
    def api_v1_next_match(tid: int):
        t = team_of(tid)
        nxt = app.extensions["nexus"].get("next_avail")
        s = nxt(t) if nxt else None
        if not s:
            return jsonify(team=t.name, next=None)
        cfg = app.extensions["nexus"]["brief_cfg"](t)
        return jsonify(team=t.name, next={
            "day": s["day"], "time": str(cfg.get("time") or "20:00"), "map": s.get("map"), "playoffs": bool(s.get("playoffs")),
            "confirmed": len(s["yes"]), "maybe": [m["name"] for m in s["maybe"]], "out": [m["name"] for m in s["no"]],
            "no_answer": [m["name"] for m in s["unknown"]], "level": s["level"],
            "url": url_for("team_availability", tid=tid, _external=True)})

    @app.get("/api/v1/players/<int:pid>/report")
    def api_v1_report(pid: int):
        p, _e = view_profile(pid)
        j = next((x for x in store.jobs(pid, limit=50) if x.status == "done"), None)
        if j is None:
            return jsonify(player=p.name, report=None)
        return jsonify(player=p.name, report={
            "id": j.id, "map": j.map, "score": j.score, "match_id": j.match_id, "played": j.started_at_match,
            "finished": j.finished_at, "url": url_for("job_report", jid=j.id, _external=True)})

    @app.get("/api/v1/players/<int:pid>/aim")
    def api_v1_aim(pid: int):
        p, _e = view_profile(pid)
        from ..stats import drills as dr
        w = dr.weekly(dr.read_runs(store.profile_dir(pid) / "stats"))
        this = w["weeks"][-1] if w.get("weeks") else {"sessions": 0, "reps": 0}
        return jsonify(player=p.name, week={"sessions": this["sessions"], "reps": this["reps"]},
                       kinds=[{"kind": k["kind"], "name": k["name"], "unit": k.get("unit"), "sessions": k["sessions"],
                               "now": k.get("now"), "before": k.get("before"), "better": k.get("better")}
                              for k in w.get("kinds", [])],
                       url=url_for("aim_maps", pid=pid, _external=True))
