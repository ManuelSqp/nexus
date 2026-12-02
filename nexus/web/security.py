"""5.8: the security log and two-factor for admins.

- Everything that matters for getting into accounts is written to the events table: logins (and how), wrong
  passwords and codes, lockouts, two-factor on or off, password changes and resets, reset and invite links, new
  devices for the Nexus app, accounts made, admin rights given or taken. With the time and the address it came from.
- Users › Security (admins) lists them, filtered by kind or person, with a summary of the last 24 hours. Kept for half a
  year.
- "Admins need two-factor login" (same page): an admin without it can only set it up (and log out) until he has."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flask import flash, g, jsonify, redirect, render_template, request, url_for

KINDS = {
    "login": "Logged in",
    "login_failed": "Wrong password",
    "lockout": "Locked for 10 minutes (wrong passwords)",
    "code_failed": "Wrong two-factor code",
    "code_lock": "Two-factor step locked for 15 minutes",
    "2fa_on": "Two-factor turned on",
    "2fa_off": "Two-factor turned off",
    "backup_codes": "New backup codes",
    "password_changed": "Password changed",
    "reset_requested": "Asked for a reset email",
    "reset_link": "Reset link made",
    "password_reset": "Password set with a reset link",
    "invite_link": "Invite link made",
    "invite_used": "Invite link used",
    "account_created": "Account made",
    "device_added": "Nexus app connected",
    "admin_changed": "Admin rights changed",
    "user_disabled": "Account disabled",
}
BAD = {"login_failed", "lockout", "code_failed", "code_lock"}
GROUPS = {"all": ("Everything", []), "bad": ("Failed and locked", sorted(BAD)),
          "logins": ("Logins", ["login", "login_failed", "lockout", "code_failed", "code_lock"]),
          "changes": ("Account changes", ["2fa_on", "2fa_off", "backup_codes", "password_changed", "password_reset",
                                          "admin_changed", "user_disabled", "device_added"]),
          "links": ("Links and new accounts", ["reset_requested", "reset_link", "invite_link", "invite_used",
                                               "account_created"])}
EXEMPT = {"two_factor_setup", "logout", "static", "i18n_catalog", "set_lang", "manifest", "service_worker", "offline",
          "healthz"}


def client_ip() -> str:
    """The person's address: behind the reverse proxy (on this machine or the LAN) the one it passes on."""
    from . import _from_proxy
    addr = request.remote_addr or ""
    if _from_proxy(addr):
        real = (request.headers.get("X-Real-IP") or "").strip()
        fwd = [x.strip() for x in (request.headers.get("X-Forwarded-For") or "").split(",") if x.strip()]
        addr = real or (fwd[-1] if fwd else addr)
    return addr[:64]


def record(store, kind: str, user=None, username: str = "", detail: str = "") -> None:
    """One line in the security log (never fails the request that writes it)."""
    try:
        uid = getattr(user, "id", None) if user is not None and not isinstance(user, int) else user
        name = username or getattr(user, "username", "") or ""
        if uid is not None and not name:
            u = store.user(uid)
            name = u.username if u else ""
        store.add_event(kind, uid, name, client_ip(), detail)
    except Exception:                                   # noqa: BLE001 (the log must never break a login)
        pass


def required(store) -> bool:
    return store.get("require_2fa_admins") == "1"


def register(app, store, admin_required) -> None:
    @app.before_request
    def admins_need_two_factor():
        """With "Admins need two-factor login" on: an admin without it sets it up first."""
        u = getattr(g, "user", None)
        if u is None or not u.is_admin or u.two_factor or not required(store):
            return None
        if request.endpoint in EXEMPT or request.endpoint is None:
            return None
        if request.path.startswith("/api/"):
            return jsonify(error="Admins need two-factor login: turn it on under Account on the website first."), 403
        if request.method == "GET":
            flash("Admins need two-factor login here. Set it up to go on (it takes a minute).", "error")
        return redirect(url_for("two_factor_setup"))

    @app.route("/admin/security", methods=["GET", "POST"])
    @admin_required
    def security_page():
        if request.method == "POST":
            on = bool(request.form.get("require_2fa_admins"))
            if on and not g.user.two_factor:
                flash("Turn on two-factor login for yourself first (Account › Two-factor login).", "error")
            else:
                store.set("require_2fa_admins", "1" if on else "")
                record(store, "admin_changed", g.user, detail="admins need two-factor: " + ("on" if on else "off"))
                flash("Admins need two-factor login now." if on else "Admins don't need two-factor login any more.", "ok")
            return redirect(url_for("security_page"))
        grp = request.args.get("show") if request.args.get("show") in GROUPS else "all"
        who = request.args.get("user", type=int)
        rows = store.events(500, GROUPS[grp][1] or None, who)
        day = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
        last = store.events(5000, sorted(BAD), since=day)
        ips: dict[str, int] = {}
        for e in last:
            ips[e["ip"] or "?"] = ips.get(e["ip"] or "?", 0) + 1
        admins = [u for u in store.users() if u.is_admin and not u.disabled]
        return render_template("security.html", rows=rows, kinds=KINDS, bad=BAD, groups=GROUPS, grp=grp, who=who,
                               users={u.id: u for u in store.users()}, day_bad=len(last),
                               day_ips=sorted(ips.items(), key=lambda x: -x[1])[:5],
                               day_logins=len(store.events(5000, ["login"], since=day)),
                               required=required(store), admins=admins)
