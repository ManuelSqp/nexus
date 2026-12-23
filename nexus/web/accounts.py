"""5.5: accounts for the whole team.

- Forgot your password? A reset link by email (Settings › Email), or one the admin makes and sends any way he likes.
- Invite links: the team owner makes a link for a player; the teammate opens it, picks a username and password, and
  his new account is linked to his player and the team (no signups needed).
- The setup wizard (/welcome): account, player, team, invites, quizzes, the app, notifications. It opens after a new
  account is made and can be opened again from Home.
"""
from __future__ import annotations

import json

from flask import abort, flash, g, redirect, render_template, request, url_for

from .. import docstore
from . import mail
from .limits import Limit
from .security import client_ip, record, site_link
from .store import validate_password, validate_username

RESET_TTL = 3600                    # a reset link works for an hour
INVITE_TTL = 14 * 86400             # an invite for two weeks
FORGOT_PER_HOUR = 5                 # reset emails one address may ask for per hour
RESETS_PER_ACCOUNT = 3               # 5.160.1: … and one account gets per hour, whoever asks


def register(app, store, admin_required, log_in) -> None:
    ext = app.extensions["nexus"]
    asked = Limit(3600)

    def link(endpoint: str, **kw) -> str:
        return url_for(endpoint, _external=True, **kw)

    def make_reset(uid: int) -> str:
        store.drop_tokens("reset", user_id=uid)
        return site_link(store, "reset_password", token=store.add_token("reset", RESET_TTL, user_id=uid))

    # ------------------------------------------------------------------ forgot / reset
    @app.route("/forgot", methods=["GET", "POST"])
    def forgot():
        sent = False
        if request.method == "POST":
            who = request.form.get("who", "").strip()
            if who and not asked.take(address=(client_ip() or "?", FORGOT_PER_HOUR)):
                u = store.user_by_email(who) if "@" in who else store.user_by_name(who)
                if u is not None:                           # 5.8: the log is for the admin only
                    record(store, "reset_requested", u, detail="email sent" if u.email and not u.disabled
                           and mail.configured(store) else "no email to send to")
                if u and u.email and not u.disabled and mail.configured(store) and not asked.take(account=(f"account {u.id}", RESETS_PER_ACCOUNT)):
                    try:
                        mail.send(store, u.email, "Nexus: reset your password",
                                  f"Hi {u.label},\n\nsomeone (hopefully you) asked to reset your Nexus password.\n"
                                  f"Open this link within an hour to choose a new one:\n\n{make_reset(u.id)}\n\n"
                                  "If it wasn't you, ignore this email: your password stays as it is.\n")
                    except Exception as e:                  # noqa: BLE001 (any mail error: log it, say the same)
                        app.logger.warning("reset mail for %s: %s", u.username, mail.describe(e))
            sent = True                                     # the same answer whoever it is (no account guessing)
        return render_template("auth_extra.html", mode="forgot", sent=sent, mail_on=mail.configured(store))

    @app.route("/reset/<token>", methods=["GET", "POST"])
    def reset_password(token: str):
        row = store.token(token, "reset")
        u = store.user(row["user_id"]) if row else None
        if u is None:
            return render_template("auth_extra.html", mode="expired"), 410
        if request.method == "POST":
            pw, pw2 = request.form.get("password", ""), request.form.get("password2", "")
            err = validate_password(pw) or ("The passwords don't match." if pw != pw2 else None)
            if not err:
                store.use_token(token)
                store.set_password(u.id, pw)
                record(store, "password_reset", u)
                if u.two_factor:                            # 5.6: the link alone never gets past two-factor
                    flash("New password saved. Log in with it and the code from your authenticator app.", "ok")
                    return redirect(url_for("login"))
                log_in(store.user(u.id))
                flash("New password saved. You're logged in.", "ok")
                return redirect(url_for("index"))
            flash(err, "error")
        return render_template("auth_extra.html", mode="reset", who=u)

    @app.post("/admin/users/<int:uid>/reset-link")
    @admin_required
    def user_reset_link(uid: int):
        u = store.user(uid)
        if u is None:
            abort(404)
        record(store, "reset_link", u, detail=f"by {g.user.username}")
        return render_template("auth_extra.html", mode="made_link", who=u, url=make_reset(u.id),
                               what="password reset link", hours=RESET_TTL // 3600)

    # ------------------------------------------------------------------ invites
    def owned_team(tid: int):
        t = store.team(tid)
        if t is None or store.team_role(tid, g.user.id) not in ("owner", "manager"):
            abort(404)
        return t

    @app.post("/teams/<int:tid>/invite/<int:pid>")
    def team_invite(tid: int, pid: int):
        t = owned_team(tid)
        m = next((x for x in t.member_list if x.get("pid") == pid), None)
        p = store.profile(pid)
        if m is None or p is None:
            abort(404)
        if m.get("user_id"):
            flash(f"{p.name} already has an account linked.", "error")
            return redirect(url_for("team_settings", tid=tid) + "#access")
        store.drop_tokens("invite", profile_id=pid)
        url = link("invite", token=store.add_token("invite", INVITE_TTL, team_id=tid, profile_id=pid))
        record(store, "invite_link", g.user, detail=f"for {p.name}#{p.tag} in {t.name}")
        return render_template("auth_extra.html", mode="made_link", who=None, player=p, team=t, url=url,
                               what="invite link", hours=INVITE_TTL // 3600)

    def accept(row: dict, uid: int) -> None:
        """Link the account to the invite's player and team."""
        tid, pid = row["team_id"], row["profile_id"]
        t, p = store.team(tid), store.profile(pid)
        if t is None or p is None:
            return
        if t.owner_id != uid and not store.has_team_access(tid, uid):
            store.add_team_access(tid, uid)
        members = []
        for m in t.member_list:
            m = {k: v for k, v in m.items() if not (k == "user_id" and v == uid)}
            if m.get("pid") == pid:
                m["user_id"] = uid
            members.append(m)
        store.update_team(tid, members=members)
        u = store.user(uid)
        if u and not u.display_name:
            store.update_user(uid, display_name=f"{p.name}#{p.tag}")

    @app.route("/invite/<token>", methods=["GET", "POST"])
    def invite(token: str):
        row = store.token(token, "invite")
        t = store.team(row["team_id"]) if row else None
        p = store.profile(row["profile_id"]) if row else None
        if t is None or p is None:
            return render_template("auth_extra.html", mode="expired"), 410
        if request.method == "POST":
            if g.user:                                       # already has an account: link it
                accept(row, g.user.id)
                store.use_token(token)
                record(store, "invite_used", g.user, detail=f"linked to {p.name}#{p.tag} in {t.name}")
                flash(f"Linked: you're {p.name} in {t.name}.", "ok")
                return redirect(url_for("welcome"))
            username = request.form.get("username", "").strip()
            pw, pw2 = request.form.get("password", ""), request.form.get("password2", "")
            email = request.form.get("email", "").strip()[:120]
            err = validate_username(username) or validate_password(pw) or (
                "The passwords don't match." if pw != pw2 else None) or (
                "That doesn't look like an email address." if email and "@" not in email else None)
            if not err and store.user_by_name(username):
                err = "This username is taken."
            if not err:
                uid = store.create_user(username, pw)
                store.update_user(uid, display_name=f"{p.name}#{p.tag}", email=email)
                accept(row, uid)
                store.use_token(token)
                record(store, "invite_used", uid, detail=f"new account for {p.name}#{p.tag} in {t.name}")
                log_in(store.user(uid))
                flash(f"Welcome, {p.name}! A few steps and you're set.", "ok")
                return redirect(url_for("welcome"))
            flash(err, "error")
        return render_template("auth_extra.html", mode="invite", player=p, team=t, owner=store.user(t.owner_id),
                               username=request.form.get("username", p.name.replace(" ", "")[:32]))

    # ------------------------------------------------------------------ email settings (admins)
    @app.post("/settings/mail")
    @admin_required
    def settings_mail():
        f = request.form
        for k in mail.KEYS:
            if k == "smtp_password" and not f.get(k):
                continue                                     # empty = keep the saved one
            v = (f.get(k) or "").strip()
            if k == "smtp_security" and v not in mail.SECURITY:
                v = "starttls"
            store.set(k, v)
        if f.get("test"):
            to = (g.user.email or "").strip()
            if not to:
                flash("Add your own email address in Account first, the test goes there.", "error")
            else:
                try:
                    mail.send(store, to, "Nexus: test email", "If you can read this, Nexus can send password reset emails.\n")
                    flash(f"Test email sent to {to}.", "ok")
                except Exception as e:                      # noqa: BLE001
                    flash(f"Sending failed: {mail.describe(e)}.", "error")
        else:
            flash("Email settings saved.", "ok")
        return redirect(url_for("settings", page="connections") + "#mail")

    # ------------------------------------------------------------------ the setup wizard
    def my_player(uid: int):
        for t in store.teams_for_user(uid):
            for m in t.member_list:
                if m.get("user_id") == uid:
                    return store.profile(m["pid"]), t
        u = store.user(uid)
        name = (u.display_name or "").strip().lower() if u else ""
        for p in store.profiles(uid):
            if name and f"{p.name}#{p.tag}".lower() == name:
                return p, None
        own = store.profiles(uid)
        return (own[0] if own else None), None

    def steps_for(u) -> list[dict]:
        from .apphealth import read_statuses
        p, _t = my_player(u.id)
        teams = store.teams_for_user(u.id)
        owned = [t for t in teams if store.team_role(t.id, u.id) in ("owner", "manager")]
        missing = [m for t in owned for m in t.member_list if not m.get("user_id") and m.get("kind") != "removed"]
        quiz = False
        if p is not None:
            sr = ext.get("stats")
            quiz = bool(sr) and docstore.exists(sr.games(p.id).path.parent / "role_quiz.json")
        notify = bool(store.push_subs(u.id)) or any(s.get("notify") for s in read_statuses(store, u.id).values())
        out = [
            {"id": "account", "title": "Your account", "done": bool(u.display_name and u.email)},
            {"id": "player", "title": "Your player", "done": p is not None},
            {"id": "team", "title": "Your team", "done": bool(teams)},
        ]
        if owned:
            out.append({"id": "invite", "title": "Invite your teammates", "done": not missing})
        out += [
            {"id": "quiz", "title": "Which role, which agent", "done": quiz},
            {"id": "app", "title": "The Nexus app", "done": bool(store.devices(u.id))},
            {"id": "notify", "title": "Notifications", "done": notify},
        ]
        return out

    ext["setup_steps"] = steps_for

    @app.route("/welcome", methods=["GET", "POST"])
    def welcome():
        u = g.user
        if request.method == "POST":
            act = request.form.get("act", "")
            if act == "account":
                email = request.form.get("email", "").strip()[:120]
                if email and "@" not in email:
                    flash("That doesn't look like an email address.", "error")
                    return redirect(url_for("welcome", step="account"))
                store.update_user(u.id, display_name=request.form.get("display_name", "").strip()[:40], email=email)
                return redirect(url_for("welcome", step="player"))
            if act == "team":
                name = request.form.get("name", "").strip()[:60]
                if name:
                    tid = store.create_team(u.id, name)
                    p, _t = my_player(u.id)
                    if p is not None:
                        store.update_team(tid, members=[{"pid": p.id, "kind": "starter", "user_id": u.id}])
                    flash(f"Team {name} created. Add the others in its ⚙ Settings › Players.", "ok")
                return redirect(url_for("welcome", step="invite"))
            if act == "done":
                try:
                    prefs = json.loads(u.prefs or "{}")
                except ValueError:
                    prefs = {}
                prefs["welcome_done"] = True
                store.update_user(u.id, prefs=json.dumps(prefs))
                return redirect(url_for("index"))
            abort(400)
        steps = steps_for(u)
        ids = [s["id"] for s in steps]
        step = request.args.get("step")
        if step not in ids:
            step = next((s["id"] for s in steps if not s["done"]), "finish")
        p, _t = my_player(u.id)
        teams = store.teams_for_user(u.id)
        owned = [t for t in teams if store.team_role(t.id, u.id) in ("owner", "manager")]
        invites = [{"t": t, "m": m, "p": store.profile(m["pid"])} for t in owned for m in t.member_list
                   if not m.get("user_id") and store.profile(m["pid"])]
        nxt = ids[ids.index(step) + 1] if step in ids and ids.index(step) + 1 < len(ids) else "finish"
        return render_template("welcome.html", steps=steps, step=step, nxt=nxt, player=p, teams=teams, invites=invites,
                               mail_on=mail.configured(store))
