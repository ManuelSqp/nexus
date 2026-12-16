"""5.1: getting started on the home page (stats/onboarding.py), and the keyboard shortcuts' page list.

The shortcuts themselves are in static/ui.js; base.html hands it the pages for the team and player in view."""
from __future__ import annotations

import json

from flask import g, jsonify, redirect, request, url_for

from ..stats import onboarding as ob


def register(app, store) -> None:
    ext = app.extensions["nexus"]

    def facts_of(user) -> tuple[dict, dict]:
        from .apphealth import read_statuses
        profiles = store.profiles(user.id)
        first = profiles[0] if profiles else None
        statuses = read_statuses(store, user.id)
        days_of = ext.get("practice_days")
        practiced = False
        if days_of:
            for p in profiles:
                try:
                    if days_of(p.id):
                        practiced = True
                        break
                except Exception:                  # a player whose files can't be read: not practiced
                    continue
        facts = {
            "player": bool(profiles),
            "key": bool(store.get("henrik_api_key")) if user.is_admin else None,
            "backup": (store.get("backup_on") == "1") if user.is_admin else None,          # 5.84: the server, in order
            "discord": bool(store.get("discord_app_id")) if user.is_admin else None,
            "google": bool(store.get("google_client_id")) if user.is_admin else None,
            "team": bool(store.teams_for_user(user.id)),
            "app": bool(store.devices(user.id)),
            "notify": bool(store.push_subs(user.id)) or any(s.get("notify") for s in statuses.values()),
            "report": bool(store.jobs_for_owner(user.id, 1)),
            "practice": practiced,
        }
        urls = {
            "player": url_for("profile_new"), "key": url_for("settings"), "team": url_for("teams"),
            "backup": url_for("settings", page="server") + "#backup", "discord": url_for("settings", page="connections") + "#discord-app", "google": url_for("settings_google"),
            "app": url_for("this_pc"), "notify": url_for("account") + "#app",
            "report": url_for("profile", pid=first.id) if first else url_for("profile_new"),
            "practice": url_for("today", pid=first.id) if first else url_for("profile_new"),
        }
        return facts, urls

    def onboarding(user) -> dict | None:
        try:
            prefs = json.loads(user.prefs or "{}")
        except ValueError:
            prefs = {}
        if prefs.get("onboard_hidden"):
            return None
        facts, urls = facts_of(user)
        return ob.card(facts, urls, False)
    ext["onboarding"] = onboarding

    # ------------------------------------------------------------------ 5.84: feedback from any page to the admins
    @app.post("/feedback")
    def feedback_send():
        from flask import flash
        text = (request.form.get("text") or "").strip()[:2000]
        from .urls import safe_next
        page = safe_next((request.form.get("page") or "")[:200], url_for("index"))
        if text:
            for u in store.users():
                if u.is_admin:
                    store.add_inbox(u.id, f"Feedback from {g.user.username}", f"{text}\n\nPage: {page}", url=page, kind="feedback")
            flash("Thanks, the admin got it.")
        return redirect(page)

    @app.post("/onboarding/hide")
    def onboarding_hide():
        try:
            prefs = json.loads(g.user.prefs or "{}")
        except ValueError:
            prefs = {}
        prefs["onboard_hidden"] = request.form.get("show") != "1"
        store.update_user(g.user.id, prefs=json.dumps(prefs))
        if request.accept_mimetypes.best == "application/json":
            return jsonify(ok=True)
        return redirect(url_for("index"))
