"""5.69: two-way Google Calendar sync (stats/gcal.py). The Nexus admin adds a Google OAuth client once (Settings ›
Google Calendar: client ID and secret from console.cloud.google.com, with this server's /gcal/callback as redirect
URI); then a team's owner connects a calendar under Team settings and the hourly tick keeps both sides in step.

The refresh token is kept in the team's sync info (the database, like the other keys); Disconnect forgets it."""
from __future__ import annotations

import datetime as dt
import secrets
from urllib.parse import quote, urlencode

import requests
from flask import abort, flash, g, redirect, render_template, request, session, url_for

from ..stats import gcal as gc

TIMEOUT = 20


class GcalError(RuntimeError):
    pass


def register(app, store, get_team) -> None:
    ext = app.extensions["nexus"]

    def client() -> tuple[str, str]:
        return (store.get("google_client_id") or "").strip(), (store.get("google_client_secret") or "").strip()

    def redirect_uri() -> str:
        base = (store.get("site_url") or "").rstrip("/")
        return (base + url_for("gcal_callback")) if base else url_for("gcal_callback", _external=True)

    def token(refresh: str) -> str:
        cid, sec = client()
        r = requests.post(gc.TOKEN_URL, data={"client_id": cid, "client_secret": sec, "refresh_token": refresh,
                                              "grant_type": "refresh_token"}, timeout=TIMEOUT)
        if r.status_code != 200:
            raise GcalError(f"Google said {r.status_code} to the token")
        return r.json()["access_token"]

    def call(method: str, path: str, tok: str, **kw):
        r = requests.request(method, gc.API + path, headers={"Authorization": f"Bearer {tok}"}, timeout=TIMEOUT, **kw)
        if r.status_code == 404 and method in ("DELETE", "PATCH"):
            return None
        if r.status_code >= 400:
            raise GcalError(f"Google Calendar said {r.status_code}")
        return r.json() if r.content else None

    # ------------------------------------------------------------------ admin: the OAuth client
    @app.route("/settings/google", methods=["GET", "POST"])
    def settings_google():
        if not g.user.is_admin:
            abort(403)
        if request.method == "POST":
            store.set("google_client_id", request.form.get("client_id", "").strip()[:200])
            if request.form.get("client_secret"):
                store.set("google_client_secret", request.form.get("client_secret", "").strip()[:200])
            flash("Saved.", "ok")
            return redirect(url_for("settings_google"))
        cid, sec = client()
        return render_template("settings_google.html", cid=cid, has_secret=bool(sec), redirect_uri=redirect_uri())

    # ------------------------------------------------------------------ a team connects
    @app.post("/teams/<int:tid>/gcal")
    def team_gcal(tid: int):
        t = get_team(tid, manage=True)
        act = request.form.get("act")
        info = t.sync_info
        if act == "connect":
            cid, _sec = client()
            if not cid:
                flash("The Nexus admin has to add Google first (Settings › Google Calendar).", "error")
                return redirect(url_for("team_settings", tid=tid) + "#gcal")
            state = secrets.token_urlsafe(16)
            session["gcal_state"] = {"s": state, "tid": tid}
            q = {"client_id": cid, "redirect_uri": redirect_uri(), "response_type": "code", "scope": gc.SCOPE,
                 "access_type": "offline", "prompt": "consent", "state": state}
            return redirect(gc.AUTH_URL + "?" + urlencode(q))
        if act == "calendar" and info.get("gcal"):
            cal = request.form.get("calendar", "").strip()[:200]
            if cal and cal in {c["id"] for c in info["gcal"].get("calendars") or []}:
                info["gcal"].update(calendar=cal, known={})
                store.update_team(tid, sync=info)
                flash("Calendar picked: the next sync fills it.", "ok")
        elif act == "sync" and info.get("gcal"):
            res = sync(store.team(tid))
            flash(res, "ok" if not res.startswith("✗") else "error")
        elif act == "disconnect":
            info.pop("gcal", None)
            info["events"] = [e for e in info.get("events") or [] if e.get("src") != "google"]
            store.update_team(tid, sync=info)
            flash("Google Calendar disconnected. (What Nexus put in it stays there.)", "ok")
        return redirect(url_for("team_settings", tid=tid) + "#gcal")

    @app.get("/gcal/callback")
    def gcal_callback():
        st = session.pop("gcal_state", None) or {}
        if not st or not secrets.compare_digest(str(st.get("s", "")), request.args.get("state", "")):
            abort(400)
        tid = int(st["tid"])
        t = get_team(tid, manage=True)
        code = request.args.get("code")
        if not code:
            flash("Google Calendar wasn't connected.", "error")
            return redirect(url_for("team_settings", tid=tid) + "#gcal")
        cid, sec = client()
        r = requests.post(gc.TOKEN_URL, data={"client_id": cid, "client_secret": sec, "code": code, "grant_type": "authorization_code",
                                              "redirect_uri": redirect_uri()}, timeout=TIMEOUT)
        refresh = r.json().get("refresh_token") if r.status_code == 200 else None
        if not refresh:
            flash("Google didn't give Nexus access. Try again.", "error")
            return redirect(url_for("team_settings", tid=tid) + "#gcal")
        try:
            items = call("GET", "/users/me/calendarList", r.json()["access_token"]).get("items") or []
        except (GcalError, KeyError, ValueError):
            items = []
        cals = [{"id": c["id"], "name": c.get("summary") or c["id"]} for c in items if c.get("accessRole") in ("owner", "writer")][:50]
        info = t.sync_info
        info["gcal"] = {"refresh": refresh, "calendar": next((c["id"] for c in items if c.get("primary")), "primary"),
                        "calendars": cals, "known": {}, "by": g.user.label}
        store.update_team(tid, sync=info)
        flash("Google Calendar connected. Pick the calendar below (a calendar just for the team works best).", "ok")
        return redirect(url_for("team_settings", tid=tid) + "#gcal")

    # ------------------------------------------------------------------ the sync
    def sync(t, now: dt.datetime | None = None) -> str:
        now = now or dt.datetime.now()
        info = t.sync_info
        gi = info.get("gcal")
        if not gi or not gi.get("refresh"):
            return "✗ Not connected."
        cal = quote(gi.get("calendar") or "primary", safe="")
        try:
            tok = token(gi["refresh"])
            evts = ext["cal_events"](t) if "cal_events" in ext else []
            known = gi.get("known") or {}
            p = gc.plan(evts, known, now)
            for e in p["create"]:
                r = call("POST", f"/calendars/{cal}/events", tok, json=gc.body(e, f"t{t.id}"))
                known[e["uid"]] = {"gid": r["id"], "h": gc.digest(e), "end": e["end"].isoformat()}
            for gid, e in p["update"]:
                call("PATCH", f"/calendars/{cal}/events/{quote(gid, safe='')}", tok, json=gc.body(e, f"t{t.id}"))
                known[e["uid"]] = {"gid": gid, "h": gc.digest(e), "end": e["end"].isoformat()}
            for uid, gid in p["delete"]:
                call("DELETE", f"/calendars/{cal}/events/{quote(gid, safe='')}", tok)
                known.pop(uid, None)
            a, b = gc.window(now)
            items = call("GET", f"/calendars/{cal}/events", tok, params={"timeMin": a, "timeMax": b, "singleEvents": "true",
                                                                      "maxResults": 100}).get("items") or []
        except (GcalError, requests.RequestException, KeyError, ValueError) as e:
            gi["error"] = str(e)[:200] if isinstance(e, GcalError) else "Google couldn't be reached."
            store.update_team(t.id, sync=info)
            return "✗ " + gi["error"]
        pulled = gc.incoming(items, list(t.map_list))
        info["events"] = gc.merge(info.get("events") or [], pulled, now.date().isoformat())
        gi.update(known=known, last=now.timestamp(), error="", pushed=len(p["create"]) + len(p["update"]), pulled=len(pulled))
        store.update_team(t.id, sync=info)
        return f"Synced: {gi['pushed']} sent to Google, {len(pulled)} from Google."

    def tick(now: dt.datetime | None = None) -> list[int]:
        now = now or dt.datetime.now()
        done = []
        if not client()[0]:
            return done
        for t in store.all_teams():
            gi = t.sync_info.get("gcal")
            if gi and gi.get("refresh") and now.timestamp() - float(gi.get("last") or 0) >= 3000:
                sync(t, now)
                done.append(t.id)
        return done
    ext.setdefault("ticks", []).append(tick)
    ext["gcal_sync"] = sync
    ext["gcal_tick"] = tick
