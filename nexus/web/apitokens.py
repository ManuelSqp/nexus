"""5.48: personal access tokens: read-only keys for your own scripts (Home Assistant, a stream overlay, a Discord bot of
your own). Made and deleted under Account › Access tokens; a token is shown once (only its hash is kept) and stops
working when the password changes, like the Windows app's keys.

A script sends `Authorization: Bearer nx_…` to /api/v1/… (only GET; web/__init__.py load_user checks the token):

- /api/v1/me                        your account, your players and your teams
- /api/v1/teams/<tid>/next-match    the team's next Premier match day (map, time, who's in)
- /api/v1/players/<pid>/report      the player's newest finished report (map, score, link)
- /api/v1/players/<pid>/aim         the player's drills this week against last week
"""
from __future__ import annotations

from flask import abort, flash, g, jsonify, make_response, redirect, render_template, request, url_for

from .security import record


def register(app, store) -> None:
    def view_profile(pid: int):
        return app.extensions["nexus"]["view_profile"](pid)

    def team_of(tid: int):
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
        token = store.add_api_token(g.user.id, name)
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
    @app.get("/api/v1/me")
    def api_v1_me():
        u = g.user
        return jsonify(user=u.display_name or u.username,
                       players=[{"id": p.id, "name": p.name, "riot_id": p.riot_id} for p in store.profiles(u.id)],
                       teams=[{"id": t.id, "name": t.name} for t in store.teams_for_user(u.id)])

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
