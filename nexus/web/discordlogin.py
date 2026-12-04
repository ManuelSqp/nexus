"""5.14: log in with Discord (OAuth2, scope "identify": only your Discord user id and name, nothing else).

Settings › Discord app needs the app's *Client secret* (Developer Portal › OAuth2) and the redirect
`<site address>/login/discord/callback` added there. Then:
- Account › *Link Discord* connects your Discord account to your Nexus account (and fills in your Discord ID for the
  team's buttons, if it's empty).
- The login page's *Log in with Discord* logs a linked account in. With two-factor on, the code is still asked.
Nobody gets an account by Discord alone: it has to be linked from a logged-in account first."""
from __future__ import annotations

import secrets
import time
from urllib.parse import urlencode

import requests
from flask import flash, g, redirect, request, session, url_for

from .security import note_login, record

AUTH = "https://discord.com/oauth2/authorize"
TOKEN = "https://discord.com/api/oauth2/token"
ME = "https://discord.com/api/users/@me"


def configured(store) -> bool:
    return bool(store.get("discord_app_id") and store.get("discord_client_secret"))


def register(app, store, log_in) -> None:
    def redirect_uri() -> str:
        base = (store.get("site_url") or "").strip().rstrip("/") or request.host_url.rstrip("/")
        return base + url_for("discord_login_callback")

    @app.get("/login/discord")
    def discord_login():
        if not configured(store):
            flash("Discord login isn't set up on this server.", "error")
            return redirect(url_for("login"))
        state = secrets.token_urlsafe(16)
        session["dl"] = {"s": state, "at": time.time(), "link": bool(g.user)}
        q = {"client_id": store.get("discord_app_id"), "redirect_uri": redirect_uri(), "response_type": "code",
             "scope": "identify", "state": state, "prompt": "none"}
        return redirect(f"{AUTH}?{urlencode(q)}")

    @app.get("/login/discord/callback")
    def discord_login_callback():
        st = session.pop("dl", None)
        if not st or st["s"] != request.args.get("state") or time.time() - st["at"] > 600 or not request.args.get("code"):
            flash("Discord login didn't work (expired or cancelled). Try again.", "error")
            return redirect(url_for("account" if g.user else "login"))
        try:
            tok = requests.post(TOKEN, data={"client_id": store.get("discord_app_id"),
                                             "client_secret": store.get("discord_client_secret"),
                                             "grant_type": "authorization_code", "code": request.args["code"],
                                             "redirect_uri": redirect_uri()}, timeout=15).json()
            me = requests.get(ME, headers={"Authorization": f"Bearer {tok['access_token']}"}, timeout=15).json()
            did = str(me["id"])
        except Exception as e:                               # noqa: BLE001
            app.logger.warning("Discord login: %s", e)
            flash("Discord didn't answer. Try again in a moment.", "error")
            return redirect(url_for("account" if g.user else "login"))
        if st.get("link") and g.user:
            other = next((u for u in store.users() if u.discord_id == did and u.id != g.user.id), None)
            if other:
                flash("That Discord account is linked to another Nexus account already.", "error")
                return redirect(url_for("account"))
            store.update_user(g.user.id, discord_id=did)
            record(store, "admin_changed", g.user, detail=f"Discord linked ({me.get('username', '')})")
            for t in store.teams_for_user(g.user.id):            # the team's buttons know him too
                ms = [dict(m, discord_id=did) if m.get("user_id") == g.user.id and not m.get("discord_id") else m
                      for m in t.member_list]
                if ms != t.member_list:
                    store.update_team(t.id, members=ms)
            flash(f"Discord linked: you can log in with {me.get('username') or 'it'} now.", "ok")
            return redirect(url_for("account") + "#discord")
        u = next((x for x in store.users() if x.discord_id == did and not x.disabled), None)
        if u is None:
            record(store, "login_failed", None, str(me.get("username") or "")[:64], "Discord account not linked")
            flash("This Discord account isn't linked to a Nexus account. Log in with your password once and link it "
                  "under Account.", "error")
            return redirect(url_for("login"))
        if u.two_factor:
            from .twofactor import begin
            return begin(u, "")
        log_in(u)
        note_login(store, u, "Discord")
        return redirect(url_for("index"))

    @app.post("/account/discord/unlink")
    def discord_unlink():
        store.update_user(g.user.id, discord_id="")
        flash("Discord unlinked from your account.", "ok")
        return redirect(url_for("account") + "#discord")
