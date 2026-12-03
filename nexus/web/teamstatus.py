"""5.13: the team's status for a dashboard (Home Assistant, a tablet on the wall, a stream overlay).

A secret link per team (team ⚙ Settings › Status for a dashboard) returns JSON, read only, no login:

    {"team": "…", "next": {"day": "2026-12-05", "time": "20:00", "what": "Match", "map": "Lotus",
                           "yes": 4, "of": 5, "maybe": 0, "no_answer": ["Ka"]}, "updated": "…"}

A new link replaces the old one; *Stop* turns it off."""
from __future__ import annotations

import hmac
import secrets
from datetime import datetime

from flask import abort, flash, jsonify, redirect, request, url_for


def token_of(t) -> str:
    return str(t.sync_info.get("status_token") or "")


def status(app, t) -> dict:
    ext = app.extensions["nexus"]
    nxt = None
    try:
        cols = [c for c in ext["avail_cols"](t, None, 21) if c["kind"] != "match" or c.get("ours")]
        sums, members, _ = ext["avail_sums"](t, cols[:4])
        s = sums[0] if sums else None
        if s:
            nxt = {"day": s.get("date") or s["day"], "time": s.get("time") or "", "what": s.get("what") or s.get("kind"),
                   "map": s.get("map") or "", "yes": len(s.get("yes") or []), "of": len(members),
                   "maybe": len(s.get("maybe") or []), "no_answer": [m["name"] for m in s.get("unknown") or []]}
    except Exception:                                        # noqa: BLE001 (a dashboard never gets an error page)
        app.logger.exception("team status")
    return {"team": t.name, "next": nxt, "updated": datetime.now().isoformat(timespec="seconds")}


def register(app, store, get_team) -> None:
    @app.get("/teams/<int:tid>/status/<token>.json")
    def team_status_json(tid: int, token: str):
        t = store.team(tid)
        if t is None or not token_of(t) or not hmac.compare_digest(token_of(t).encode(), (token or "").encode()):
            abort(404)
        r = jsonify(status(app, t))
        r.headers["Cache-Control"] = "private, max-age=60"
        r.headers["Access-Control-Allow-Origin"] = "*"        # a dashboard on another address may read it
        return r

    @app.post("/teams/<int:tid>/status-link")
    def team_status_link(tid: int):
        t = get_team(tid, manage=True)
        info = dict(t.sync_info)
        if request.form.get("stop"):
            info.pop("status_token", None)
            flash("The status link doesn't work any more.", "ok")
        else:
            info["status_token"] = secrets.token_urlsafe(18)
            flash("New status link made (the old one stopped working).", "ok")
        store.update_team(tid, sync=info)
        return redirect(url_for("team_settings", tid=tid) + "#status-link")

    app.extensions["nexus"]["status_url"] = lambda t: (url_for("team_status_json", tid=t.id, token=token_of(t), _external=True)
                                                       if token_of(t) else "")
