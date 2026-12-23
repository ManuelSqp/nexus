"""5.8: the security log and two-factor for admins.

- Everything that matters for getting into accounts is written to the events table: logins (and how), wrong
  passwords and codes, lockouts, two-factor on or off, password changes and resets, reset and invite links, new
  devices for the Nexus app, accounts made, admin rights given or taken. With the time and the address it came from.
- Users › Security (admins) lists them, filtered by kind or person, with a summary of the last 24 hours. Kept for half a
  year.
- "Admins need two-factor login" (same page): an admin without it can only set it up (and log out) until he has.
- 5.9: a login from an address the account never logged in from before sends its email a note ("Not you? Change your
  password"). Same place = the same IPv4 /24 or IPv6 /64, so a home connection's changing address doesn't count as new.
  Each user can turn it off under Account."""
from __future__ import annotations

import ipaddress
import json
import threading
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from flask import current_app, flash, g, jsonify, redirect, render_template, request, url_for
from flask.sessions import SecureCookieSessionInterface

from . import mail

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
    "username_changed": "Login name changed",
    "reset_requested": "Asked for a reset email",
    "reset_link": "Reset link made",
    "password_reset": "Password set with a reset link",
    "invite_link": "Invite link made",
    "invite_used": "Invite link used",
    "account_created": "Account made",
    "device_added": "Nexus app connected",
    "api_token_added": "Access token made",
    "logout_everywhere": "Logged out everywhere",
    "admin_changed": "Admin rights changed",
    "perm_changed": "Allowed to update Nexus",
    "user_disabled": "Account disabled",
}
BAD = {"login_failed", "lockout", "code_failed", "code_lock"}
GROUPS = {"all": ("Everything", []), "bad": ("Failed and locked", sorted(BAD)),
          "logins": ("Logins", ["login", "login_failed", "lockout", "code_failed", "code_lock"]),
          "changes": ("Account changes", ["2fa_on", "2fa_off", "backup_codes", "password_changed", "username_changed",
                                          "password_reset",
                                          "admin_changed", "perm_changed", "user_disabled", "device_added", "api_token_added", "logout_everywhere"]),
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


def public_origin() -> str:
    """5.16.3: the address the person's browser shows (scheme://host), also behind the reverse proxy: Nginx Proxy
    Manager talks plain http to Nexus and says "https" in X-Forwarded-Proto (it doesn't always send X-Forwarded-Host;
    then the Host header is already the public one)."""
    from . import _from_proxy
    host, scheme = request.host, request.scheme
    if _from_proxy(request.remote_addr or ""):
        host = (request.headers.get("X-Forwarded-Host") or host).split(",")[0].strip()
        scheme = (request.headers.get("X-Forwarded-Proto") or scheme).split(",")[0].strip().lower()
    return f"{scheme if scheme in ('http', 'https') else 'https'}://{host}"


def is_local(url: str) -> bool:
    """An address that only works at home: an IP of the LAN, localhost, a name without a dot."""
    host = (urlsplit(url).hostname or "").lower()
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return "." not in host or host.endswith((".local", ".lan", ".home", ".internal"))


def site_link(store, endpoint: str, **kw) -> str:
    """5.160.1: a link for an email. It goes to the address the admin opens Nexus at, never to the one in the request: anyone
    can ask for a reset email with another host in it, and the link would have carried the reset key there."""
    base = (store.get("site_url") or "").rstrip("/")
    return base + url_for(endpoint, **kw) if base else url_for(endpoint, _external=True, **kw)


class Sessions(SecureCookieSessionInterface):
    """The login cookie is only sent over https once you logged in over https."""

    def get_cookie_secure(self, app) -> bool:
        return request.is_secure or super().get_cookie_secure(app)


class Forwarded:
    """5.130.3: behind the reverse proxy, the address the browser shows. Nginx Proxy Manager talks plain http to Nexus
    and says "https" in X-Forwarded-Proto, so request.host_url, request.url and url_for(_external=True) all said
    http://. For a proxy we may believe (on this machine or the LAN, as public_origin) the scheme and host it reports
    are taken over before Flask sees the request. The client's own address (REMOTE_ADDR) stays as it is: client_ip()
    reads it from the proxy's headers itself."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        from . import _from_proxy
        if _from_proxy(environ.get("REMOTE_ADDR")):
            proto = (environ.get("HTTP_X_FORWARDED_PROTO") or "").split(",")[0].strip().lower()
            if proto in ("http", "https"):
                environ["wsgi.url_scheme"] = proto
            host = (environ.get("HTTP_X_FORWARDED_HOST") or "").split(",")[0].strip()
            if host:
                environ["HTTP_HOST"] = host
        return self.wsgi_app(environ, start_response)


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


def same_place(a: str, b: str) -> bool:
    """The same IPv4 /24 or IPv6 /64 (a home line's address changes now and then, the network part rarely)."""
    if not a or not b:
        return False
    try:
        x, y = ipaddress.ip_address(a), ipaddress.ip_address(b)
    except ValueError:
        return a == b
    if x.version != y.version:
        return False
    bits = 24 if x.version == 4 else 64
    return ipaddress.ip_network(f"{x}/{bits}", strict=False) == ipaddress.ip_network(f"{y}/{bits}", strict=False)


def wants_login_mail(user) -> bool:
    try:
        return json.loads(user.prefs or "{}").get("login_mail", True) is not False
    except ValueError:
        return True


def device_of(ua: str) -> str:
    """'Chrome on Windows' from the user agent (roughly; only to recognise it)."""
    ua = ua or ""
    os_ = next((n for k, n in (("Windows", "Windows"), ("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"),
                                ("Mac OS", "macOS"), ("Linux", "Linux")) if k in ua), "")
    br = next((n for k, n in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"),
                               ("Safari/", "Safari")) if k in ua), "")
    if "python-requests" in ua or "NexusApp" in ua:
        return "the Nexus app"
    return " on ".join(x for x in (br, os_) if x) or (ua[:60] or "unknown")


def note_login(store, user, how: str) -> bool:
    """Write the login to the log; from a new place, email the account (5.9). -> whether it was a new place."""
    ip = client_ip()
    prior = [e["ip"] for e in store.events(300, ["login"], user.id)]
    record(store, "login", user, detail=how)
    new = bool(prior) and bool(ip) and not any(same_place(ip, p) for p in prior)
    if not new or not user.email or not wants_login_mail(user) or not mail.configured(store):
        return new
    when = current_app.jinja_env.filters["localtime"](datetime.now(timezone.utc).isoformat(timespec="seconds"))
    body = (f"Hi {user.label},\n\nsomeone just logged into your Nexus account ({user.username}) from an address it "
            f"hasn't been used from before:\n\n  When:    {when}\n  Address: {ip}\n  Device:  "
            f"{device_of(request.headers.get('User-Agent', ''))}\n  How:     {how}\n\n"
            "Was it you (new network, phone data, a friend's place)? Then there's nothing to do.\n\n"
            f"Not you? Change your password right away: {site_link(store, 'account')}\n"
            "Turning on two-factor login on the same page means a password alone gets nobody in.\n\n"
            "You can turn these emails off under Account › In-game name and email.\n")

    def send() -> None:
        try:
            mail.send(store, user.email, "Nexus: login from a new address", body)
        except Exception as e:                          # noqa: BLE001 (a mail problem never blocks a login)
            current_app.logger.warning("login mail for %s: %s", user.username, mail.describe(e))

    if current_app.testing:
        send()
    else:                                               # don't make the login wait for the mail server
        app = current_app._get_current_object()

        def run() -> None:
            with app.app_context():
                send()
        threading.Thread(target=run, daemon=True).start()
    return new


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


# ---------------------------------------------------------------------------- 5.39: security headers
# Every page may only run its own scripts (inline ones included: the pages have them), load its own styles, fonts,
# workers and frames, and show pictures and media from anywhere (agent icons, video thumbnails). No plugins, no other
# site may frame a page, no other base address. NEXUS_CSP=off turns the content policy off (other headers stay).
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob: https:; media-src 'self' data: blob: https:; font-src 'self' data:; "
       "connect-src 'self'; worker-src 'self' blob:; frame-src 'self'; frame-ancestors 'self'; "
       "object-src 'none'; base-uri 'self'")
HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "SAMEORIGIN",
           "Referrer-Policy": "strict-origin-when-cross-origin",
           "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
           "Cross-Origin-Opener-Policy": "same-origin"}


def install_headers(app) -> None:
    import os

    @app.after_request
    def security_headers(resp):
        for k, v in HEADERS.items():
            resp.headers.setdefault(k, v)          # a page that set its own (e.g. no-referrer) keeps it
        if resp.mimetype == "text/html" and os.environ.get("NEXUS_CSP", "").lower() != "off":
            resp.headers.setdefault("Content-Security-Policy", CSP)
        return resp
