"""5.6: two-factor login (web/totp.py does the codes).

- Account › Two-factor login: turn it on (scan the QR code with an authenticator app, type one code to confirm, keep
  the ten backup codes), make new backup codes, or turn it off (password and a code).
- Logging in: after the password, /login/code asks for the 6-digit code (or a backup code). The password alone never
  logs in, and neither does a password reset link. Five wrong codes end the attempt; ten wrong codes for one account
  within 15 minutes lock its code step for 15 minutes, whoever tries.
- The admin can turn it off for someone who lost his phone and his backup codes (Users › the user).
- The Nexus app logs in through the website, so it asks for the code the same way."""
from __future__ import annotations

import threading
import time

from flask import abort, flash, g, redirect, render_template, request, session, url_for

from . import totp
from .limits import own_password
from .security import note_login, record, required
from .urls import local_path

PENDING_S = 300                    # the code step has to be done within 5 minutes of the password
FAILS_PER_TRY = 5
FAILS_PER_USER = 10
LOCK_S = 900


_lock = threading.Lock()
_fails: dict[int, list[float]] = {}       # account id -> times of wrong codes (the web and the app's API share it)


def locked(uid: int) -> bool:
    recent = [t for t in _fails.get(uid, []) if time.time() - t < LOCK_S]
    _fails[uid] = recent
    return len(recent) >= FAILS_PER_USER


def take(uid: int) -> bool:
    """5.160.1: one try at a code. Counted before the check, one request at a time; a right code clears it (right())."""
    with _lock:
        if locked(uid):
            return False
        _fails[uid].append(time.time())
        return True


def right(uid: int) -> None:
    with _lock:
        _fails.pop(uid, None)


def begin(user, next_url: str = ""):
    """The password was right: ask for the code next (nobody is logged in until it's typed)."""
    session.clear()
    session.update(tf_uid=user.id, tf_sk=user.session_key, tf_at=time.time(), tf_fails=0,
                   tf_next=local_path(next_url) or "")
    return redirect(url_for("login_code"))


def check_code(store, user, code: str) -> str:
    """'totp' or 'backup' when the code is right (and uses it up), else ''."""
    step = totp.check(user.totp_secret, code, int(user.totp_last or 0))
    if step is not None:
        store.two_factor_used(user.id, step=step)
        return "totp"
    left = totp.use_backup(user.totp_backup, code)
    if left is not None:
        store.two_factor_used(user.id, backup=left)
        return "backup"
    return ""


def register(app, store, admin_required, log_in) -> None:
    def pending_user():
        uid, at = session.get("tf_uid"), session.get("tf_at") or 0
        if not uid or time.time() - at > PENDING_S:
            return None
        u = store.user(uid)
        if u is None or u.disabled or not u.two_factor or session.get("tf_sk") != u.session_key:
            return None
        return u

    @app.route("/login/code", methods=["GET", "POST"])
    def login_code():
        if g.user:
            return redirect(url_for("index"))
        u = pending_user()
        if u is None:
            session.clear()
            flash("Log in again (the code step takes at most 5 minutes).", "error")
            return redirect(url_for("login"))
        if request.method == "POST":
            if not take(u.id):
                session.clear()
                record(store, "code_lock", u, detail="code step tried while locked")
                flash("Too many wrong codes for this account. Try again in 15 minutes.", "error")
                return redirect(url_for("login"))
            how = check_code(store, u, request.form.get("code", ""))
            if how:
                nxt = session.get("tf_next") or url_for("index")
                right(u.id)
                log_in(store.user(u.id))
                note_login(store, u, "password and " + ("backup code" if how == "backup" else "two-factor code"))
                if how == "backup":
                    n = totp.backup_left(store.user(u.id).totp_backup)
                    flash(f"Logged in with a backup code: {n} left. Make new ones under Account if you're running low.",
                          "ok" if n > 2 else "error")
                return redirect(nxt)
            record(store, "code_failed", u)
            if locked(u.id):
                record(store, "code_lock", u)
            session["tf_fails"] = int(session.get("tf_fails") or 0) + 1
            if session["tf_fails"] >= FAILS_PER_TRY:
                session.clear()
                flash("Too many wrong codes. Log in again.", "error")
                return redirect(url_for("login"))
            flash("That code didn't work. Check that your phone's time is right, or use a backup code.", "error")
            return render_template("auth_extra.html", mode="code", who=u), 401
        return render_template("auth_extra.html", mode="code", who=u)

    # ------------------------------------------------------------------ Account › Two-factor login
    @app.route("/account/two-factor", methods=["GET", "POST"])
    def two_factor_setup():
        u = g.user
        if request.method == "POST" and request.form.get("action") == "on":
            secret = session.get("tf_new") or ""
            step = totp.check(secret, request.form.get("code", "")) if secret else None
            if step is None:
                flash("That code didn't match. Scan the QR code again (or type the key) and use the newest code.", "error")
                return redirect(url_for("two_factor_setup"))
            codes, stored = totp.new_backup()
            session["sk"] = store.set_two_factor(u.id, secret, stored)
            store.two_factor_used(u.id, step=step)
            record(store, "2fa_on", u)
            session.pop("tf_new", None)
            return render_template("two_factor.html", mode="codes", codes=codes, first=True)
        if u.two_factor:
            return render_template("two_factor.html", mode="on", left=totp.backup_left(u.totp_backup))
        secret = session.get("tf_new") or totp.new_secret()
        session["tf_new"] = secret
        link = totp.uri(secret, u.username)
        return render_template("two_factor.html", mode="setup", qr=totp.qr_svg(link), key=totp.grouped(secret), link=link)

    @app.post("/account/two-factor/change")
    def two_factor_change():
        """New backup codes, or off. Both need a code (or a backup code); off also needs the password."""
        u = g.user
        if not u.two_factor:
            return redirect(url_for("two_factor_setup"))
        action = request.form.get("action")
        if locked(u.id):
            flash("Too many wrong codes. Try again in 15 minutes.", "error")
            return redirect(url_for("two_factor_setup"))
        if action == "off" and not own_password(store, app.extensions["nexus"]["logins"], u, request.form.get("password", "")):
            flash("Wrong password.", "error")
            return redirect(url_for("two_factor_setup"))
        if action == "off" and required(store) and u.is_admin:
            flash("Admins need two-factor login here, so you can't turn it off. New phone? Another admin can turn it "
                  "off for you (Users), then you set it up again.", "error")
            return redirect(url_for("two_factor_setup"))
        if not take(u.id) or not check_code(store, store.user(u.id), request.form.get("code", "")):
            record(store, "code_failed", u, detail="in Account")
            flash("That code didn't work.", "error")
            return redirect(url_for("two_factor_setup"))
        right(u.id)
        if action == "off":
            session["sk"] = store.set_two_factor(u.id, "")
            record(store, "2fa_off", u)
            flash("Two-factor login is off. Your other devices are logged out.", "ok")
            return redirect(url_for("account") + "#two-factor")
        if action == "backup":
            codes, stored = totp.new_backup()
            store.two_factor_used(u.id, backup=stored)
            record(store, "backup_codes", u)
            return render_template("two_factor.html", mode="codes", codes=codes, first=False)
        abort(400)

    @app.post("/admin/users/<int:uid>/two-factor-off")
    @admin_required
    def user_two_factor_off(uid: int):
        u = store.user(uid)
        if u is None:
            abort(404)
        if u.id == g.user.id:
            flash("Turn your own off under Account (with a code).", "error")
            return redirect(url_for("user_edit", uid=uid))
        store.set_two_factor(uid, "")
        record(store, "2fa_off", u, detail=f"by {g.user.username}")
        app.logger.warning("admin %s turned off two-factor login for %s", g.user.username, u.username)
        flash(f"Two-factor login is off for {u.username}, and he's logged out everywhere. He can turn it on again under "
              "Account.", "ok")
        return redirect(url_for("user_edit", uid=uid))
