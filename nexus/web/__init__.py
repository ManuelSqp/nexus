"""nexus web app.

User accounts with separate workspaces (players, reports, notes, playbooks,
uploads), server settings for admins, match list, coaching jobs with a shared
queue, a round-notes editor and the reports, all in the browser.
Start with:  nexus web   (then open http://<this machine>:10070)
"""
from __future__ import annotations

import functools
import json
import os
import re
import secrets
import shutil
import socket
import sqlite3
import tempfile
import threading
import time
import uuid
from urllib.parse import urlsplit
from datetime import datetime
from pathlib import Path

import requests
from flask import (Flask, abort, flash, g, jsonify, redirect, render_template, request, send_file,
                   session, url_for)

from .. import __version__, pipeline
from ..henrik import HenrikError
from ..modes import mode_name
from .jobs import JobRunner
from .statsjobs import StatsRunner
from .urls import safe_next, same_page
from .store import (MIN_PASSWORD, MODES, PLATFORMS, REGIONS, Store, parse_roi, validate_password,
                    validate_username)
from .uploads import CHUNK_BYTES, MAX_REQUEST_BYTES, UploadError, Uploads

VIDEO_EXT = {".mp4", ".mkv", ".mov", ".webm", ".avi"}
QUEUES = [("", "All queues"), ("premier", "Premier"), ("competitive", "Competitive"),
          ("unrated", "Unrated"), ("swiftplay", "Swiftplay"), ("custom", "Custom")]
HISTORY_TTL_S = 120
HISTORY_ERROR_S = 30          # 5.128: a failed match list is shown again for this long
HISTORY_PAGE = 10     # full matches per page (each uncached match costs one API request)
STORED_PAGE = 20      # stored-archive rows per page (one API request per page)
PLAYBOOK_EXAMPLE = (Path(__file__).parent / "playbook_example.yaml").read_text()
PUBLIC_ENDPOINTS = {"login", "signup", "setup", "static", "shared_report", "shared_strats", "team_status_json", "shared_vod", "manifest", "service_worker", "offline",
                    "i18n_catalog", "set_lang", "companion_login", "team_calendar_feed",   # 4.86: calendar apps don't log in
                    "discord_interactions",                  # 4.98: Discord signs its calls instead (Ed25519)
                    "healthz",                               # 5.2: an uptime monitor; says only ok or not
                    "forgot", "reset_password", "invite",    # 5.5: password reset and invite links
                    "login_code", "passkey_login_options", "passkey_login",   # 5.14
                    "discord_login", "discord_login_callback", "player_card",
                    "status_page"}                                                               # 5.90: only when switched on                            # 5.6: the two-factor step (password already checked)
MAX_LOGIN_FAILS = 5
LOCKOUT_S = 600
MAX_CACHE_ENTRIES = 200                # match-list cache (one entry per player / queue / page)
MAX_FAILS_ADDRESS, MAX_FAILS_NAME = 40, 30          # 5.160.1: wrong passwords from one address, and for one name from anywhere
API_RATE = 60                          # 5.53: access token requests a minute
_api_rate: dict[str, tuple[int, int]] = {}
_api_rate_lock = threading.Lock()


from .ui import fonts_url, ui_prefs
from .. import i18n
from . import coachratings, riotcheck, teamplaybook
from ..coach.llm import month_cost as claude_month_cost
from . import backup as _backups
from .twofactor import begin as two_factor_begin, register as register_two_factor
from .. import docstore
from .security import client_ip, is_local, note_login, public_origin, Sessions, record as security_log, register as register_security, wants_login_mail
from .models import choices as model_choices, last_choice, picked as picked_model
from .. import atomic

# AGPL-3.0 section 13: everyone using this server can get the source of the version it runs. A changed version
# (a fork) sets NEXUS_SOURCE_URL to where its code is.
SOURCE_URL = os.environ.get("NEXUS_SOURCE_URL") or f"https://github.com/ManuelSqp/nexus/tree/v{__version__}"

# one-click tags on the notes page (they add the words to the note; your own sentence is still the best part)
NOTE_TAGS = ["died alone", "not traded", "late rotate", "over-rotated", "peeked too early", "util too early",
             "util too late", "dry peek on entry", "crosshair too low", "lost the 1v1", "good call", "bad call",
             "should have saved", "played for time well"]


def _stale(iso: str, seconds: float) -> bool:
    """True if the timestamp is empty, unreadable or older than `seconds`."""
    try:
        return (datetime.now().astimezone() - datetime.fromisoformat(iso.replace("Z", "+00:00"))).total_seconds() > seconds
    except (ValueError, TypeError, AttributeError):
        return True


def _host_boot() -> float | None:
    """When the machine itself booted (Linux), for the uptime tooltip."""
    try:
        return time.time() - float(Path("/proc/uptime").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return None



def _from_proxy(addr: str | None) -> bool:
    """A request that came through a reverse proxy we may believe (X-Forwarded-Host): one on this machine or the
    local network. Straight from the internet the header could say anything."""
    import ipaddress
    try:
        ip = ipaddress.ip_address((addr or "").split("%")[0])
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private

def create_app(data_dir: Path, config_seed: Path | None = None, start_workers: bool = True) -> Flask:
    started_at = time.time()
    store = Store(data_dir)
    store.seed_from_config(config_seed)
    if start_workers:                                # 5.106.2: tell the update service which version runs here
        from ..self_update import mark_running
        mark_running(store.data_dir, __version__)
    runner = JobRunner(store, int(store.get("workers") or 1))
    from .worker import external as _worker_external
    worker_elsewhere = start_workers and _worker_external()      # 5.10: `nexus worker` runs jobs and the scheduler
    runner.passive = worker_elsewhere
    if start_workers and not worker_elsewhere:
        runner.recover()

    uploads = Uploads(store.data_dir / "tmp")

    app = Flask(__name__)
    from .security import Forwarded
    app.wsgi_app = Forwarded(app.wsgi_app)                  # 5.130.3: https:// links behind the reverse proxy
    from .speed import install as install_speed
    install_speed(app)                                       # gzip + caching; first, so it runs after every other hook
    app.secret_key = store.get("secret_key")
    app.session_interface = Sessions()                       # 5.160.1: Secure on https
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_REQUEST_BYTES,  # VODs come in chunks (uploads.py)
        SESSION_COOKIE_SAMESITE="Lax",         # blocks cross-site form posts (CSRF) in browsers
        SESSION_COOKIE_HTTPONLY=True,
    )
    from ..coach.llm import set_usage_file
    set_usage_file(store.data_dir / "llm_usage.json")       # what Claude calls cost (Server overview)
    stats_runner = StatsRunner(store)
    app.extensions["nexus"] = {"store": store, "runner": runner, "stats": stats_runner, "uploads": uploads}
    history_cache: dict[tuple, tuple[float, list[dict]]] = {}
    history_errors: dict[tuple, tuple[float, str]] = {}                 # 5.128
    from .limits import Limit, own_password
    logins = app.extensions["nexus"]["logins"] = Limit(LOCKOUT_S)

    # ------------------------------------------------------------------ helpers
    def get_profile(pid: int):
        p = store.profile(pid)
        if p is None or p.owner_id != g.user.id:
            abort(404)                         # other users' data simply doesn't exist for you
        return p

    def get_job(jid: str):
        j = store.job(jid)
        if j is None or store.job_owner(jid) != g.user.id:
            abort(404)
        return j

    def admin_required(view):
        @functools.wraps(view)
        def wrapped(*a, **k):
            if not g.user.is_admin:
                abort(403)
            return view(*a, **k)
        return wrapped

    def vod_dir_error(text: str) -> str | None:
        """A recordings folder an admin typed in: an existing folder on this server, and when NEXUS_VOD_ROOTS is set
        (folders separated by the system's path separator) inside one of those. The message doesn't echo the path."""
        if not text:
            return None
        p = os.path.join(os.path.realpath(os.path.expanduser(text)), "")          # resolved, ending in a separator
        roots = [os.path.join(os.path.realpath(os.path.expanduser(r)), "")
                 for r in os.environ.get("NEXUS_VOD_ROOTS", "").split(os.pathsep) if r.strip()]
        base = next((r for r in roots if p.startswith(r)), None) if roots else os.path.join(os.path.abspath(os.sep), "")
        if base is None or not p.startswith(base):
            return "This recordings folder isn't allowed on this server."
        if not os.path.isdir(p):
            return "Recordings folder not found on this server."
        return None

    def vod_root(user) -> Path | None:
        d = (user.vod_dir or "").strip()
        if not d:
            return None
        p = Path(d).expanduser()
        return p if p.is_dir() else None

    def list_vods(user, match_end: float | None) -> tuple[list[dict], str | None]:
        root = vod_root(user)
        if root is None:
            return [], None
        files = []
        for f in root.rglob("*"):
            try:
                if f.suffix.lower() not in VIDEO_EXT or len(f.relative_to(root).parts) > 3 or not f.is_file():
                    continue
                st = f.stat()
            except OSError:
                continue
            files.append({"rel": str(f.relative_to(root)), "name": f.name, "mtime": st.st_mtime,
                          "size": st.st_size})
        files.sort(key=lambda x: -x["mtime"])
        files = files[:100]
        suggested = None
        if match_end and files:
            # a recording is saved when it stops = shortly after the match ends
            best = min(files, key=lambda x: abs(x["mtime"] - match_end))
            if abs(best["mtime"] - match_end) < 20 * 60:
                suggested = best["rel"]
        return files, suggested

    def resolve_vod(user, rel: str) -> Path | None:
        root = vod_root(user)
        if root is None:
            return None
        p = (root / rel).resolve()
        if root.resolve() not in p.parents or not p.is_file() or p.suffix.lower() not in VIDEO_EXT:
            return None
        return p

    def ollama_models() -> tuple[list[str], str | None]:
        try:
            r = requests.get(store.get("ollama_url").rstrip("/") + "/api/tags", timeout=2)
            r.raise_for_status()
            return sorted(m.get("name", "") for m in r.json().get("models", [])), None
        except Exception as e:
            return [], str(e)

    def log_in(user) -> None:
        session.clear()
        session.permanent = True
        session["uid"] = user.id
        session["sk"] = user.session_key

    def redirect_next(default: str = "/"):
        """Redirect to ?next= when it's a page of this site, else to default (see urls.local_path)."""
        return redirect(safe_next(request.args.get("next"), default))

    def form_int(name: str, default: int, lo: int, hi: int) -> int | None:
        """Integer form field in [lo, hi]; None if it isn't one."""
        raw = request.form.get(name, "").strip()
        if not raw:
            return default
        try:
            val = int(raw)
        except ValueError:
            return None
        return val if lo <= val <= hi else None

    def job_quota_error(uid: int) -> str | None:
        limit = int(store.get("max_jobs_per_user") or 3)
        if store.active_jobs_for_owner(uid) >= limit:
            return (f"You already have {limit} reports queued or running. "
                    "Wait until one finishes before starting another.")
        return None

    def signup_enabled() -> bool:
        return store.get("allow_signup") == "1"

    def delete_user_data(uid: int) -> None:
        """An account and its data (5.24: accountdelete.py, the same as deleting your own; their teams go too)."""
        from .accountdelete import wipe
        wipe(store, runner, uid)

    # ------------------------------------------------------------- templating
    @app.template_filter("localtime")
    def localtime(iso: str) -> str:
        if not iso:
            return ""
        try:
            return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone().strftime("%d.%m.%Y %H:%M")
        except ValueError:
            return iso

    @app.template_filter("ago")
    def ago(iso: str) -> str:
        """'online now' / '12 min ago' / '3 h ago' / 'yesterday 21:14' / '28.10.2026'."""
        if not iso:
            return ""
        try:
            t = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone()
        except ValueError:
            return iso
        now_ = datetime.now().astimezone()
        mins = (now_ - t).total_seconds() / 60
        if mins < 5:
            return "online now"
        if mins < 60:
            return f"{int(mins)} min ago"
        if t.date() == now_.date():
            return f"{int(mins // 60)} h ago"
        if (now_.date() - t.date()).days == 1:
            return t.strftime("yesterday %H:%M")
        if (now_.date() - t.date()).days < 7:
            return t.strftime("%a %H:%M")
        return t.strftime("%d.%m.%Y")

    @app.template_filter("epoch")
    def epoch(ts: float) -> str:
        return datetime.fromtimestamp(ts).strftime("%d.%m.%Y %H:%M")

    app.jinja_env.filters["mode_name"] = mode_name             # "hurm" is Team Deathmatch

    @app.template_filter("mode_label")
    def mode_label(m: str) -> str:
        return {"both": "Team + me", "team": "Team / IGL", "player": "Only me"}.get(m, m)

    @app.template_filter("filesize")
    def filesize(n: int) -> str:
        for unit in ("B", "KB", "MB", "GB"):
            if n < 1024:
                return f"{n:.0f} {unit}"
            n /= 1024
        return f"{n:.1f} TB"

    def _nav_week(teams) -> dict:
        """Sidebar hint: this week's Premier map per team (cheap: the schedule is cached)."""
        fn = app.extensions["nexus"].get("week_map")
        out = {}
        for t in teams:
            if not fn or not t.premier_info.get("tag"):
                continue
            try:
                out[t.id] = fn(t) or ""
            except Exception:
                out[t.id] = ""
        return out

    def _nav_live(teams) -> dict:
        """Sidebar hint: teams whose match is about now (match day, from 90 min before the match time)."""
        fn = app.extensions["nexus"].get("match_window")
        out = {}
        for t in teams:
            try:
                out[t.id] = bool(fn and fn(t))
            except Exception:
                out[t.id] = False
        return out

    def _nav_quiz(p) -> int:
        """Sidebar hint: questions waiting in your quiz."""
        if p is None:
            return 0
        try:
            q = app.extensions["nexus"]["stats"].read_quiz(p.id)
        except Exception:
            return 0
        played = {r.get("created") for r in q.get("results") or []}
        return len(q.get("questions") or []) if q.get("questions") and q.get("created") not in played else 0

    def _kv_web() -> bool:
        from ..stats import kovaaks as _kv
        return _kv.WEB

    def _nav_card(pid) -> str:
        from .home import newest_card
        try:
            return newest_card(app.extensions["nexus"]["stats"], pid) if pid else ""
        except Exception:                            # noqa: BLE001 (the menu never fails over a picture)
            return ""

    def _card_of_url(url) -> str:
        """5.161.0: the player card for a page's top (_ui.html), from the player's address there."""
        m = re.fullmatch(r"/profiles/(\d+)", str(url or ""))
        return _nav_card(int(m[1])) if m else ""
    app.jinja_env.globals["card_of_url"] = _card_of_url

    @app.context_processor
    def inject():
        user = getattr(g, "user", None)
        nav_ps = store.profiles(user.id) if user else []
        nav_ts = store.teams_for_user(user.id) if user else []
        nav_me = next((p for p in nav_ps if p.riot_id.lower() == (user.display_name or "").lower()), nav_ps[0] if nav_ps else None) if user else None
        nav_team = next((t for t in nav_ts if t.id == session.get("nav_tid")), nav_ts[0] if nav_ts else None)
        nav_player = next((p for p in nav_ps if p.id == session.get("nav_pid")), nav_me)
        return {
            "nav_team": nav_team,
            "nav_manage": bool(nav_team and user and store.team_role(nav_team.id, user.id) in ("owner", "manager")),
            "nav_player": nav_player,
            "nav_week": _nav_week(nav_ts),
            "nav_live": _nav_live(nav_ts),
            "nav_quiz": _nav_quiz(nav_me),
            "nav_inbox": store.inbox_unread(user.id) if user else 0,     # 4.92: the bell
            "user": user,
            "nav_profiles": nav_ps,
            "nav_teams": nav_ts,
            "nav_me": nav_me,
            "nav_card": lambda pid: _nav_card(pid),          # the player card for the menu's avatars (home.newest_card)
            "has_api_key": bool(store.get("henrik_api_key")),
            "signup_enabled": signup_enabled(),
            "min_password": MIN_PASSWORD,
            "app_version": __version__,
            "source_url": SOURCE_URL,
            "ui": user.ui if user else ui_prefs({}),
            "lang": getattr(g, "lang", i18n.DEFAULT),
            "langs": i18n.LANGS,
            "ui_fonts": fonts_url(user.ui["style"]) if user else "",
            "app_started": int(started_at),
            "server_now": int(time.time()),
            "server_tz": time.strftime("%Z") or "UTC",
            "host_boot": _host_boot(),
            "llm_choices": model_choices(store, user) if user else [],
            "llm_last": last_choice(user) if user else "",
            "kovaaks_on": _kv_web(),
            "new_version": bool(user) and store.get(f"seen_version:{user.id}") not in ("", __version__),
        }

    # ------------------------------------------------------------------- auth
    @app.before_request
    def same_origin_only():
        """Forms may only be sent from this site (CSRF). Browsers add Origin (or at least Referer) to
        every POST; a form on another site carries that site's address and is refused."""
        if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
            return None
        src = request.headers.get("Origin") or request.headers.get("Referer")
        if not src:
            return None                        # not a browser (CLI, scripts): SameSite cookies still apply
        allowed = {request.host}
        if _from_proxy(request.remote_addr):         # behind a reverse proxy on this machine or the LAN only
            allowed.add(request.headers.get("X-Forwarded-Host", ""))
        if urlsplit(src).netloc not in allowed:
            return render_template("error.html", error_page=True, code=403,
                                   msg="This form was sent from another website and was blocked."), 403
        return None

    @app.before_request
    def load_user():
        g.user = None
        # people not logged in: the language they picked on the login page, else their browser's
        g.lang = request.cookies.get("vc-lang") if request.cookies.get("vc-lang") in i18n.LANGS else \
            i18n.pick(request.headers.get("Accept-Language"))
        if store.user_count() == 0:
            # fresh install (or upgrade from the version without accounts): create the admin first
            if request.endpoint not in ("setup", "static"):
                return redirect(url_for("setup"))
            return None
        if request.path.startswith("/api/companion/"):
            # the companion app: its own device key (Authorization: Bearer vc_...), never the browser session
            auth = request.headers.get("Authorization", "")
            found = store.device_user(auth[7:].strip()) if auth.startswith("Bearer ") else None
            if found:
                g.user, g.device_id = found
                g.lang = g.user.ui["lang"]
                return None
            if request.endpoint in PUBLIC_ENDPOINTS:
                return None
            return jsonify(error="Log in again in the app (the key was removed or the password changed)."), 401
        if request.path.startswith("/api/v1/"):
            # 5.48: personal access tokens (Authorization: Bearer nx_...): read only, never the browser session
            if request.method not in ("GET", "HEAD"):
                return jsonify(error="Access tokens can only read."), 405
            auth = request.headers.get("Authorization", "")
            info = store.api_token_info(auth[7:].strip()) if auth.startswith("Bearer ") else None
            if info is None:
                return jsonify(error="A valid access token is needed (Account › Access tokens)."), 401
            u, scope = info
            if not api_rate_ok(auth[7:].strip()):                         # 5.53: a script in a loop can't flood it
                return jsonify(error=f"Too many requests: at most {API_RATE} a minute per token."), 429
            g.user, g.api_token, g.api_scope = u, True, scope
            g.lang = u.ui["lang"]
            return None
        uid = session.get("uid")
        if uid:
            u = store.user(uid)
            if u and not u.disabled and session.get("sk") == u.session_key:
                g.user = u
                g.lang = u.ui["lang"]
                if request.endpoint != "static" and _stale(u.last_seen, 60):
                    store.touch_user(u.id)             # "last active" on the Users page
            else:
                session.clear()
        if g.user is not None and request.method == "GET":
            _remember_site()
        if g.user is not None and not store.get(f"seen_version:{g.user.id}"):
            # first visit of this account since the changelog exists: nothing to announce yet
            store.set(f"seen_version:{g.user.id}", __version__)
        if g.user is not None and request.method == "GET" and request.view_args:
            # the sidebar works on "your current team" and "your current player": the last ones you opened
            for arg, key in (("tid", "nav_tid"), ("pid", "nav_pid")):
                v = request.view_args.get(arg)
                if isinstance(v, int) and session.get(key) != v:
                    session[key] = v
        if g.user is None and request.endpoint not in PUBLIC_ENDPOINTS:
            if request.path.startswith("/api/"):
                return jsonify(error="login required"), 401
            # 5.153.1: a button pressed after the login ran out: its address may not open as a page, so Home then
            opens = request.url_rule is None or "GET" in (request.url_rule.methods or ())
            return redirect(url_for("login", next=request.path if opens else None))
        return None

    _site: dict = {}

    def _remember_site() -> None:
        """The address people open Nexus at (4.16), for links in Discord posts sent from background jobs
        (check-in reminder). Behind a reverse proxy on this machine or the LAN: the forwarded host.
        5.160.1: only an admin's visit sets it (anyone can send a request with another host in it), and an address
        that only works at home never replaces the public one."""
        saved = store.get("site_url")
        if saved and not g.user.is_admin:
            return
        url = public_origin()                       # 5.16.3: also https behind a proxy without X-Forwarded-Host
        scheme, host = url.split("://", 1)
        if scheme in ("http", "https") and host and _site.get("url") != url:
            _site["url"] = url
            if saved != url and not (saved and is_local(url) and not is_local(saved)):
                store.set("site_url", url)

    def _discord_lang(url: str) -> str | None:
        for t in store.all_teams():
            info = t.discord_info or {}
            if url in {info.get(k) for k in ("prep_url", "focus_url", "review_url", "clips_url")}:
                return info.get("lang")
        return None
    from .. import discord as _discord
    _discord.LANG_OF = _discord_lang

    @app.after_request
    def translate_page(resp):
        """Pages for people who use another language than English: translated on the way out (see i18n)."""
        lang = getattr(g, "lang", i18n.DEFAULT)
        if lang != i18n.DEFAULT and resp.mimetype == "text/html" and not resp.direct_passthrough and resp.status_code != 304:
            try:
                resp.set_data(i18n.translate_html(resp.get_data(as_text=True), lang))
            except Exception:
                pass                                 # better English than no page
        return resp

    @app.get("/i18n/<lang>.json")
    def i18n_catalog(lang: str):
        if lang not in i18n.LANGS or lang == i18n.DEFAULT:
            abort(404)
        resp = jsonify(i18n.client_catalog(lang))
        resp.headers["Cache-Control"] = "public, max-age=86400"
        return resp


    @app.post("/account/pins")
    def account_pin():
        """5.153.0: pin a page of the menu to its top, or take it off again."""
        from .ui import PINS_MAX, clean_pins
        try:
            prefs = json.loads(g.user.prefs or "{}")
        except ValueError:
            prefs = {}
        ep, pins = request.form.get("page", ""), clean_pins(prefs.get("pins"))
        rule = next((r for r in app.url_map.iter_rules(ep)), None) if ep in app.view_functions else None
        if rule is None or not rule.arguments <= {"pid", "tid"} or "GET" not in (rule.methods or ()):
            abort(400)
        if ep in pins:
            pins.remove(ep)
        elif len(pins) >= PINS_MAX:
            flash(f"At most {PINS_MAX} pinned pages: take one off first.", "error")
        else:
            pins.append(ep)
        prefs["pins"] = pins
        store.update_user(g.user.id, prefs=json.dumps(prefs))
        return redirect(safe_next(request.form.get("next"), url_for("index")))     # 5.153.1: the page it was pressed on

    @app.get("/lang/<lang>")
    def set_lang(lang: str):
        """The language switch on the login page (a cookie; logged-in users pick it under Account)."""
        if lang not in i18n.LANGS:
            abort(404)
        resp = redirect_next(url_for("login"))
        resp.set_cookie("vc-lang", lang, max_age=365 * 86400, samesite="Lax", secure=request.is_secure, httponly=True)
        if g.user is not None:
            try:
                prefs = json.loads(g.user.prefs or "{}")
            except ValueError:
                prefs = {}
            prefs["lang"] = lang
            store.update_user(g.user.id, prefs=json.dumps(prefs))
        return resp

    @app.route("/setup", methods=["GET", "POST"])
    def setup():
        if store.user_count() > 0:
            return redirect(url_for("login"))
        orphans = len(store._all("SELECT id FROM profiles WHERE owner_id IS NULL"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            pw, pw2 = request.form.get("password", ""), request.form.get("password2", "")
            err = validate_username(username) or validate_password(pw) or (
                "The passwords don't match." if pw != pw2 else None)
            if not err:
                uid = store.create_user(username, pw, is_admin=True, vod_dir=store.get("vod_dir"))
                security_log(store, "account_created", uid, detail="the first admin")
                claimed = store.claim_orphans(uid)
                store.set("access_password_hash", "")     # replaced by accounts
                log_in(store.user(uid))
                flash(f"Welcome, {username}. You are the admin."
                      + (f" Your existing {claimed} player(s) and their reports are in your workspace." if claimed else ""),
                      "ok")
                return redirect(url_for("index"))
            flash(err, "error")
        return render_template("auth.html", mode="setup", orphans=orphans)

    def check_login(username: str, password: str):
        """-> (user, '', 200) or (None, why, HTTP status). Five wrong passwords per address and username lock it for
        10 minutes (the login page and the companion app share this). 5.160.1: counted before the check (limits.py), by
        the visitor's own address and not the proxy's: a stranger's wrong guesses don't lock you out at once."""
        ip, name = client_ip(), username.lower()[:64]
        key = f"{ip}|{name}"
        if logins.take(both=(key, MAX_LOGIN_FAILS), address=(ip, MAX_FAILS_ADDRESS), name=(f"|{name}", MAX_FAILS_NAME)):
            return None, "Too many failed attempts. Try again in 10 minutes.", 429
        user = store.verify_login(username, password)
        if user:
            logins.right(key, ip, f"|{name}")
            return user, "", 200
        known = store.user_by_name(username)                       # 5.8: the security log
        security_log(store, "login_failed", known.id if known else None, username[:64],
                     "" if known else "no such user")
        if logins.count(key) >= MAX_LOGIN_FAILS:
            security_log(store, "lockout", known.id if known else None, username[:64])
        return None, "Wrong username or password.", 401

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("index"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            user, err, code = check_login(username, request.form.get("password", ""))
            if user:
                if user.two_factor:                                # 5.6: the code from the authenticator app next
                    return two_factor_begin(user, request.args.get("next") or "")
                log_in(user)
                note_login(store, user, "password")
                return redirect_next()
            flash(err, "error")
            return render_template("auth.html", mode="login", username=username), code
        return render_template("auth.html", mode="login", username="")

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        if not signup_enabled():
            abort(404)
        if g.user:
            return redirect(url_for("index"))
        username = ""
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            pw, pw2 = request.form.get("password", ""), request.form.get("password2", "")
            err = validate_username(username) or validate_password(pw) or (
                "The passwords don't match." if pw != pw2 else None)
            if not err and store.user_by_name(username):
                err = "This username is taken."
            if not err:
                uid = store.create_user(username, pw)
                store.update_user(uid, display_name=request.form.get("display_name", "").strip()[:40])
                security_log(store, "account_created", uid, detail="signed up")
                log_in(store.user(uid))
                flash(f"Welcome, {username}! A few steps and you're set.", "ok")
                return redirect(url_for("welcome"))                # 5.5: the setup wizard
            flash(err, "error")
        return render_template("auth.html", mode="signup", username=username,
                               display_name=request.form.get("display_name", ""))

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/changelog")
    def changelog():
        """5.131.0: 25 versions per page (the whole file was one 380 KB page); ?all=1 shows everything at once."""
        store.set(f"seen_version:{g.user.id}", __version__)
        versions = [v for v in _changelog() if v["items"] or v["version"] != "Unreleased"]   # an empty Unreleased: no block
        if request.args.get("all"):
            return render_template("changelog.html", versions=versions, pages=None, page=0, everything=True)
        per = CHANGELOG_PER_PAGE
        pages = [{"n": i // per, "first": versions[i]["version"],
                  "last": versions[min(i + per, len(versions)) - 1]["version"]} for i in range(0, len(versions), per)]
        page = min(max(request.args.get("page", 0, type=int), 0), max(len(pages) - 1, 0))
        return render_template("changelog.html", versions=versions[page * per:(page + 1) * per], pages=pages,
                               page=page, everything=False)

    @app.route("/account", methods=["GET", "POST"])
    def account():
        if request.method == "POST" and request.form.get("look"):
            from .ui import ANIMATIONS, STYLES
            f = request.form
            prefs = {"style": f.get("style") if f.get("style") in STYLES else "pitch",
                     "anim": {k: bool(f.get(f"anim_{k}")) for k in ANIMATIONS}, "llm": last_choice(g.user)}
            try:
                old_prefs = json.loads(g.user.prefs or "{}")
            except ValueError:
                old_prefs = {}
            if f.get("lang") in i18n.LANGS:
                prefs["lang"] = f.get("lang")
            for k in ("home_seen", "home_prev", "notify", "lang", "avail", "login_mail", "hide_online", "quiet", "week_mail", "pins"):   # 4.91, 5.42, 5.53, 5.153
                if old_prefs.get(k) and k not in prefs:
                    prefs[k] = old_prefs[k]
            from .ui import NAVS, WIDTHS
            prefs["nav"] = f.get("nav") if f.get("nav") in NAVS else (old_prefs.get("nav") if old_prefs.get("nav") in NAVS else "side")
            prefs["width"] = f.get("width") if f.get("width") in WIDTHS else (old_prefs.get("width") if old_prefs.get("width") in WIDTHS else "auto")
            if f.get("contrast") in ("high", "auto"):                 # 5.55
                prefs["contrast"] = f.get("contrast")
            store.update_user(g.user.id, prefs=json.dumps(prefs))
            flash(f"Style: {STYLES[prefs['style']][0]}.", "ok")
            return redirect(url_for("account") + "#look")
        if request.method == "POST" and request.form.get("notify"):
            from .push import KINDS
            try:
                prefs = json.loads(g.user.prefs or "{}")
            except ValueError:
                prefs = {}
            prefs["notify"] = {k: bool(request.form.get(f"n_{k}")) for k in KINDS}
            qa, qb = request.form.get("quiet_from", ""), request.form.get("quiet_to", "")      # 5.53: quiet hours
            if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", qa) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", qb) and qa != qb:
                prefs["quiet"] = {"from": qa, "to": qb}
            else:
                prefs.pop("quiet", None)
            store.update_user(g.user.id, prefs=json.dumps(prefs))
            flash("Notification settings saved.", "ok")
            return redirect(url_for("account") + "#app")
        if request.method == "POST" and "display_name" in request.form:
            email = request.form.get("email", g.user.email or "").strip()[:120]      # 5.5: for password resets
            if email and "@" not in email:
                flash("That doesn't look like an email address.", "error")
                return redirect(url_for("account"))
            try:
                prefs = json.loads(g.user.prefs or "{}")
            except ValueError:
                prefs = {}
            prefs["login_mail"] = bool(request.form.get("login_mail"))          # 5.9
            prefs["week_mail"] = bool(request.form.get("week_mail"))            # 5.59
            prefs["hide_online"] = not request.form.get("show_online")            # 5.42: who's online
            store.update_user(g.user.id, display_name=request.form["display_name"].strip()[:40], email=email,
                              prefs=json.dumps(prefs))
            flash("Saved.", "ok")
            return redirect(url_for("account"))
        if request.method == "POST":
            if not own_password(store, logins, g.user, request.form.get("current", "")):
                flash("Your current password is wrong.", "error")
            else:
                pw, pw2 = request.form.get("password", ""), request.form.get("password2", "")
                err = validate_password(pw) or ("The new passwords don't match." if pw != pw2 else None)
                if err:
                    flash(err, "error")
                else:
                    session["sk"] = store.set_password(g.user.id, pw)
                    security_log(store, "password_changed", g.user)
                    flash("Password changed. Other devices were logged out.", "ok")
            return redirect(url_for("account"))
        usage = store.usage_by_user().get(g.user.id, {"profiles": 0, "jobs": 0})
        from .ui import ANIMATIONS, NAVS, STYLES, WIDTHS
        from .push import KINDS, available as push_ok, wants
        return render_template("account.html", navs=NAVS, widths=WIDTHS, push_kinds={k: v for k, v in KINDS.items() if k != "admin" or g.user.is_admin}, push_ok=push_ok(),
                               login_mail=wants_login_mail(g.user),
                               week_mail=__import__("nexus.web.weekmail", fromlist=["wants"]).wants(g.user),
                               mail_on=__import__("nexus.web.mail", fromlist=["configured"]).configured(store),
                               hide_online=__import__("nexus.web.online", fromlist=["hidden"]).hidden(g.user),
                               passkey_n=len(app.extensions["nexus"]["passkeys_of"](g.user.id)),
                               my_profiles=store.profiles(g.user.id),
                               push_on={k: wants(g.user, k) for k in KINDS}, push_devices=len(store.push_subs(g.user.id)), usage=usage, vod_root=vod_root(g.user), styles=STYLES, animations=ANIMATIONS,
                               devices=store.devices(g.user.id), api_tokens=store.api_tokens(g.user.id),   # 5.48
                               quiet=__import__("nexus.web.push", fromlist=["quiet_hours"]).quiet_hours(g.user),    # 5.53
                               my_teams=store.teams_for_user(g.user.id),
                               scope_names={**{f"p:{p.id}": p.name for p in store.profiles(g.user.id)},
                                            **{f"t:{t.id}": t.name for t in store.teams_for_user(g.user.id)}},
                               api_max=store.API_TOKENS_MAX)

    @app.post("/account/username")
    def account_username():
        """5.133.0: change the name you log in with (not the in-game name). Needs the current password; you stay
        logged in (the session goes by the account's id, not its name)."""
        new = request.form.get("username", "").strip()
        if not own_password(store, logins, g.user, request.form.get("current", "")):
            flash("Your current password is wrong.", "error")
        elif new == g.user.username:
            flash("That's already your login name.", "error")
        else:
            old = g.user.username
            err = store.rename_user(g.user.id, new)
            if err:
                flash(err, "error")
            else:
                security_log(store, "username_changed", store.user(g.user.id), detail=f"{old} → {new}")
                flash(f"Your login name is now {new}. Use it the next time you log in.", "ok")
        return redirect(url_for("account") + "#login-name")

    @app.post("/account/devices/<int:device_id>/delete")
    def device_delete(device_id: int):
        if store.delete_device(g.user.id, device_id):
            flash("Device logged out.", "ok")
        return redirect(url_for("account") + "#devices")

    # -------------------------------------------------------------- quick search (Ctrl+K)
    @app.get("/api/search-index")
    def search_index():
        out = []
        add = lambda kind, label, url, sub="": out.append({"kind": kind, "label": label, "url": url, "sub": sub})  # noqa: E731
        seen = set()
        for p in store.profiles(g.user.id):
            seen.add(p.id)
            add("player", p.riot_id, url_for("stats", pid=p.id), "stats & maps")
            for ep, lbl in (("agents_roles", "agents & roles"), ("rounds_page", "rounds · buys · pistols"), ("teammates_page", "teammates"), ("habits", "habits"), ("aim", "aim & warm-up"), ("ask_coach", "ask the coach"), ("progress", "rank & progress"), ("training", "training"),
                            ("quiz", "quiz"), ("pros", "pros & videos"), ("profile", "matches & reports"), ("today", "today"),
                            ("trainer", "aim trainer"), ("aim_maps", "aim on maps · your deaths as drills · hold an angle · tracking · clear a site"), ("aim_insights", "aim insights"), ("gear_check", "mouse & monitor"),
                            ("callouts", "callouts"), ("maps3d", "3d maps"), ("sound_trainer", "sound"), ("reaction", "reaction time"), ("replay_files", "replay files · upload"),
                            ("strafe_drill", "counter-strafe")):                                  # 5.77
                if ep not in app.view_functions:
                    continue
                add("player", f"{p.name} · {lbl}", url_for(ep, pid=p.id))
        for t in store.teams_for_user(g.user.id):
            tabs = [("team", "comps"), ("team_sheet", "comp sheet"), ("team_premier", "this week"), ("team_availability", "availability"), ("team_brief", "match-day brief"),
                    ("team_division", "opponents"), ("team_replay_prep", "replay scouting"), ("team_economy", "team buys · economy"), ("team_match", "match screen"), ("team_practice", "practice plan"), ("team_evening", "review evening"), ("team_drafts", "drafts"),
                    ("team_plans", "game plans"), ("team_strats", "strat book"), ("team_lineups", "lineups"),
                    ("team_focus", "weekly focus"), ("team_overview", "player overview"), ("team_roles_page", "roles"),
                    ("team_notes", "notes"), ("team_questions", "open strat questions"), ("team_polls", "polls · votes"), ("team_rules", "team rules · rulebook"), ("team_checkin", "check-in"), ("team_scrims", "scrims"),
                    ("team_recordings", "recordings"), ("team_aimboard", "aim board"),
                    ("team_rounds", "rounds · retakes · spike"), ("team_month", "month · duties · birthdays"), ("team_goals", "goal pool"),   # 5.77
                    ("team_clips", "clip of the week"), ("team_welcome", "welcome tour"), ("team_comms_drill", "comms drill"),
                    ("team_records", "records · badges"), ("team_lineup_quiz", "lineup quiz")]
            if t.owner_id == g.user.id:
                tabs.append(("team_settings", "members, maps & discord"))
            add("team", t.name, url_for("team", tid=t.id), "comps")
            for ep, lbl in tabs[1:]:
                if ep in app.view_functions:
                    add("team", f"{t.name} · {lbl}", url_for(ep, tid=t.id))
            for m in t.map_list:
                add("map", f"{m} · game plans", url_for("team_plans", tid=t.id, map=m), t.name)
                add("map", f"{m} · drafts", url_for("team_drafts", tid=t.id, map=m), t.name)
            for d in store.drafts(t.id):
                add("draft", d["name"], url_for("team_drafts", tid=t.id, map=d["map"], d=d["id"]), f"{d['map']} · {t.name}")
            for s in store.strats(t.id):
                add("strat", s["name"], url_for("strat_edit", tid=t.id, sid=s["id"]), f"{s['map']} {s['side']} · {t.name}")
            for f in app.extensions["nexus"].get("search_extra", []):         # 5.52: scrims, lineups, comms
                try:
                    for kind, label, url, sub in f(t):
                        add(kind, label, url, sub)
                except Exception:                                            # noqa: BLE001
                    pass
            for pid in {m["pid"] for m in t.member_list} - seen:
                p = store.profile(pid)
                if p:
                    seen.add(pid)
                    add("player", p.riot_id, url_for("stats", pid=pid), f"{t.name} · stats")
                    add("player", f"{p.name} · progress", url_for("progress", pid=pid), t.name)
        for ep, lbl in (("scrim_board", "Find a scrim"), ("sub_pool", "Find a sub")):          # 5.77: server-wide pages
            if ep in app.view_functions:
                add("page", lbl, url_for(ep))
        for p in store.profiles(g.user.id):                               # 5.52: your newest reports
            for j in store.jobs(p.id, limit=25):
                if j.status == "done":
                    add("report", f"{j.map or '?'} {j.score or ''}".strip(), url_for("job", jid=j.id),
                        f"{p.name} · report {(j.started_at_match or j.created_at or '')[:10]}")
        add("page", "Account & look", url_for("account"))
        add("page", "What's new", url_for("changelog"))
        add("page", "Add a player", url_for("profile_new"))
        if g.user.is_admin:
            add("page", "Settings", url_for("settings"))
            add("page", "Users", url_for("users"))
        return jsonify(out)

    # -------------------------------------------------------------- dashboard
    @app.get("/")
    def index():
        profiles = store.profiles(g.user.id)
        counts = {p.id: store.job_count(p.id, 1000) for p in profiles}
        teams = []
        for t in store.teams_for_user(g.user.id):
            tnames = {p.id: p.name for p in store.profiles(t.owner_id)}
            ms = [m for m in t.member_list if m["pid"] in tnames]
            teams.append({"t": t, "starters": [tnames[m["pid"]] for m in ms if m["kind"] == "starter"],
                          "subs": [tnames[m["pid"]] for m in ms if m["kind"] == "sub"],
                          "shared": t.owner_id != g.user.id,
                          "focus": app.extensions["nexus"]["stats"].my_focus(t, g.user.id)})
        # "what's new" is measured from your previous visit to this page
        from .home import today
        try:
            prefs = json.loads(g.user.prefs or "{}")
        except ValueError:
            prefs = {}
        # a "visit" lasts 30 minutes: coming back to Home within it still shows what was new when it started
        now_ = time.time()
        last_seen = float(prefs.get("home_seen") or 0)
        new_visit = now_ - last_seen > 1800
        if new_visit:
            prefs["home_prev"] = last_seen or (now_ - 3 * 86400)
        since = float(prefs.get("home_prev") or (now_ - 3 * 86400))
        td = today(app, store, app.extensions["nexus"]["stats"], g.user, since)
        # 4.96.1: saved when a visit starts, else at most every 5 minutes (was: a database write on every Home load)
        if new_visit or now_ - last_seen > 300:
            prefs["home_seen"] = now_
            store.update_user(g.user.id, prefs=json.dumps(prefs))
        from .home import profile
        pick = next((p for p in profiles if str(p.id) == request.args.get("p")), td["me"]["p"] if td["me"] else None)
        pf = profile(store, app.extensions["nexus"]["stats"], pick) if pick else None
        if pf:
            pf["own"] = pick.owner_id == g.user.id       # 5.106: else the team player you play as (no Coach it)
        down = store.get("henrik_down")
        return render_template("index.html", profiles=profiles, pf=pf, counts=counts, teams=teams, td=td,
                               henrik_down=int(down) if down.isdigit() else 0, weekday=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                               onboard=app.extensions["nexus"]["onboarding"](g.user) if "onboarding" in app.extensions["nexus"] else None)

    # --------------------------------------------------------------- profiles
    def _profile_form_values() -> dict:
        f = request.form
        return {
            "name": f.get("name", "").strip(),
            "tag": f.get("tag", "").strip().lstrip("#"),
            "region": f.get("region", "eu"),
            "platform": f.get("platform", "pc"),
            "mode": f.get("mode", "both"),
            "language": f.get("language", "English").strip() or "English",
            "playbook": f.get("playbook", "").replace("\r\n", "\n"),
        }

    def _validate_profile(v: dict) -> str | None:
        if not v["name"] or not v["tag"]:
            return "Riot name and tag are required."
        if "#" in v["name"]:
            return "Enter the name without #TAG; the tag goes in its own field."
        if v["region"] not in REGIONS or v["platform"] not in PLATFORMS or v["mode"] not in MODES:
            return "Invalid region / platform / mode."
        return teamplaybook.playbook_error(v["playbook"])       # 5.30: shared with the team playbook

    def _riot_check(v: dict, old=None) -> tuple[str | None, str | None, bool]:
        """5.24.1 (riotcheck.py): -> (why it can't be saved, a note after saving, offer "Save anyway").
        Puts the name and tag as Riot writes them and the account's region into v."""
        if old is not None and (old.name.lower(), old.tag.lower()) == (v["name"].lower(), v["tag"].lower()):
            return None, None, False                     # the same Riot ID: nothing to check
        r = riotcheck.check(store, v["name"], v["tag"])
        if r["state"] == "unknown":
            return (None, None, False) if request.form.get("anyway") else (r["msg"], None, True)
        if r["state"] == "no_region":
            return None, r["msg"], False
        if r["state"] == "found":
            v["name"], v["tag"] = r["name"], r["tag"]
            if r["region"] in REGIONS and r["region"] != v["region"]:
                v["region"] = r["region"]
                return None, f"Region set to {r['region'].upper()}: that's where this account plays.", False
        return None, None, False

    @app.route("/profiles/new", methods=["GET", "POST"])
    def profile_new():
        v = {"name": "", "tag": "", "region": "eu", "platform": "pc", "mode": "both",
             "language": "English", "playbook": ""}
        anyway = False
        if request.method == "POST":
            v = _profile_form_values()
            err = _validate_profile(v)
            note = None
            if not err:
                err, note, anyway = _riot_check(v)
            if not err:
                try:
                    pid = store.create_profile(g.user.id, **v)
                    flash(f"Added {v['name']}#{v['tag']}.", "ok")
                    if note:
                        flash(note, "warn")
                    return redirect(url_for("profile", pid=pid))
                except sqlite3.IntegrityError:
                    err = "You already have a player with this Riot ID."
            flash(err, "error")
        return render_template("profile_form.html", v=v, profile=None, regions=REGIONS,
                               platforms=PLATFORMS, example=PLAYBOOK_EXAMPLE, anyway=anyway)

    @app.route("/profiles/<int:pid>/edit", methods=["GET", "POST"])
    def profile_edit(pid: int):
        p = get_profile(pid)
        v = {k: getattr(p, k) for k in ("name", "tag", "region", "platform", "mode", "language", "playbook")}
        anyway = False
        if request.method == "POST":
            v = _profile_form_values()
            err = _validate_profile(v)
            note = None
            if not err:
                err, note, anyway = _riot_check(v, old=p)
            if not err:
                try:
                    store.update_profile(pid, **v)
                    history_cache.clear()
                    flash("Saved.", "ok")
                    if note:
                        flash(note, "warn")
                    return redirect(url_for("profile", pid=pid))
                except sqlite3.IntegrityError:
                    err = "You already have a player with this Riot ID."
            flash(err, "error")
        return render_template("profile_form.html", v=v, profile=p, regions=REGIONS,
                               platforms=PLATFORMS, example=PLAYBOOK_EXAMPLE, active_pid=pid, anyway=anyway,
                               team_pb=store.playbook_team(p))

    @app.post("/profiles/<int:pid>/delete")
    def profile_delete(pid: int):
        p = get_profile(pid)
        if any(j.status == "running" for j in store.jobs(pid, 100_000)):
            flash(f"A report for {p.riot_id} is being made right now; delete the player when it's done.", "error")
            return redirect(url_for("profile", pid=pid))
        for j in store.jobs(pid, 100_000):
            runner.delete(j.id)
        from ..stats import myspots
        myspots.unshare(store.data_dir, pid=pid)        # 5.25: their spots' codes
        store.delete_profile(pid)
        shutil.rmtree(store.profile_dir(pid), ignore_errors=True)
        docstore.delete_under(store.profile_dir(pid))          # 5.12
        flash(f"Deleted {p.riot_id}.", "ok")
        return redirect(url_for("index"))

    @app.post("/api/profiles/order")
    def profiles_order():
        data = request.get_json(silent=True)          # JSON only: a cross-site form can't send this
        if not isinstance(data, dict) or not isinstance(data.get("order"), list):
            return jsonify(error="expected {\"order\": [ids]}"), 400
        try:
            store.reorder_profiles(g.user.id, [int(x) for x in data["order"]])
        except (TypeError, ValueError):
            return jsonify(error="the order must be a list of your players' ids"), 400
        return jsonify(ok=True)

    @app.get("/profiles/<int:pid>")
    def profile(pid: int):
        p = get_profile(pid)
        queue = request.args.get("queue", "")
        source = "stored" if request.args.get("source") == "stored" else "recent"
        try:
            page = max(0 if source == "recent" else 1, int(request.args.get("page", 0 if source == "recent" else 1)))
        except ValueError:
            page = 0 if source == "recent" else 1
        key = (pid, p.name.lower(), p.tag.lower(), p.region, queue, source, page)
        rows, error, total = [], None, None
        cached = history_cache.get(key)
        failed = history_errors.get(key)
        if cached and not request.args.get("refresh") and time.time() - cached[0] < HISTORY_TTL_S:
            rows, total = cached[1]
        elif failed and not request.args.get("refresh") and time.time() - failed[0] < HISTORY_ERROR_S:
            error = failed[1]                                  # 5.128: HenrikDev just failed: don't ask again right away
        elif not store.get("henrik_api_key"):
            error = ("Add the HenrikDev API key in Settings to load matches." if g.user.is_admin
                     else "No HenrikDev API key is set yet. Ask the admin to add one in Settings.")
        else:
            try:
                cfg = store.build_config(p)
                if source == "recent":
                    rows = pipeline.history(cfg, queue=queue or None, size=HISTORY_PAGE, start=page * HISTORY_PAGE)
                else:
                    rows, total = pipeline.stored_history(cfg, queue=queue or None, page=page, size=STORED_PAGE)
                if len(history_cache) >= MAX_CACHE_ENTRIES:
                    del history_cache[min(history_cache, key=lambda k: history_cache[k][0])]
                history_cache[key] = (time.time(), (rows, total))
            except HenrikError as e:
                error = str(e)
            except requests.RequestException as e:
                error = f"Could not reach the HenrikDev API: {e}"
            if error:
                if len(history_errors) >= MAX_CACHE_ENTRIES:
                    history_errors.clear()
                history_errors[key] = (time.time(), error)
        page_size = HISTORY_PAGE if source == "recent" else STORED_PAGE
        has_older = len(rows) >= page_size and (total is None or page * page_size < total)
        jobs = store.jobs(pid, 100)
        latest_done = {}
        for j in jobs:
            if j.status == "done" and j.match_id not in latest_done:
                latest_done[j.match_id] = j
        notes_dir = store.profile_dir(pid) / "notes"
        noted = {f.stem for f in notes_dir.glob("*.yaml")} if notes_dir.exists() else set()
        return render_template("profile.html", p=p, rows=rows, error=error, queue=queue, queues=QUEUES,
                               jobs=jobs, latest_done=latest_done, noted=noted, active_pid=pid,
                               source=source, page=page, has_older=has_older, total=total)

    @app.get("/profiles/<int:pid>/open")
    def profile_open(pid: int):
        get_profile(pid)
        mid = request.args.get("match_id", "").strip()
        if not mid:
            return redirect(url_for("profile", pid=pid))
        if not pipeline.valid_match_id(mid):
            flash("That doesn't look like a match ID (letters, digits and dashes only).", "error")
            return redirect(url_for("profile", pid=pid))
        return redirect(url_for("coach", pid=pid, match_id=mid))

    # ---------------------------------------------------------------- uploads
    @app.errorhandler(UploadError)
    def upload_error(e: UploadError):
        return jsonify(error=str(e), received=e.received), e.status

    @app.post("/api/uploads")
    def upload_begin():
        data = request.get_json(silent=True)          # JSON only: a cross-site form can't send this
        if not isinstance(data, dict) or type(data.get("size")) is not int or data["size"] <= 0:
            raise UploadError("expected {\"name\": file name, \"size\": bytes}")
        name = str(data.get("name") or "")
        if Path(name).suffix.lower() not in VIDEO_EXT:
            raise UploadError("Unsupported video type (use mp4, mkv, mov or webm).")
        if err := job_quota_error(g.user.id):
            raise UploadError(err, 429)
        if data["size"] > float(store.get("max_upload_gb") or 20) * 1024 ** 3:
            raise UploadError(f"The upload is too big (limit {store.get('max_upload_gb')} GB, set by the admin).", 413)
        return jsonify(id=uploads.begin(g.user.id, name, data["size"]).id, chunk=CHUNK_BYTES)

    @app.put("/api/uploads/<upload_id>")
    def upload_chunk(upload_id: str):
        offset = request.args.get("offset", "")
        if not offset.isdigit():
            raise UploadError("offset missing")
        return jsonify(received=uploads.write(g.user.id, upload_id, int(offset), request.stream, request.content_length))

    # ------------------------------------------------------------------ coach
    def _load(p, match_id):
        if not pipeline.valid_match_id(match_id):
            abort(404)                         # web: match IDs only, never file paths
        cfg = store.build_config(p)
        match = pipeline.load_match(cfg, match_id)
        puuid = pipeline.focus_player(cfg, match)
        return cfg, match, puuid

    @app.route("/profiles/<int:pid>/coach/<match_id>", methods=["GET", "POST"])
    def coach(pid: int, match_id: str):
        p = get_profile(pid)
        try:
            cfg, match, puuid = _load(p, match_id)
        except (HenrikError, ValueError, requests.RequestException) as e:
            flash(str(e), "error")
            return redirect(url_for("profile", pid=pid))
        if why := pipeline.coachable(match):
            flash(why, "error")
            return redirect(url_for("profile", pid=pid))

        if request.method == "POST":
            if err := job_quota_error(g.user.id):
                flash(err, "error")
                return redirect(same_page())
            f = request.form
            mode = f.get("mode", p.mode)
            if mode not in MODES:
                mode = p.mode
            anchor_round = form_int("anchor_round", 1, 1, len(match.rounds))
            anchor_kill = form_int("anchor_kill", 1, 1, 50)
            if anchor_round is None or anchor_kill is None:
                flash(f"Anchor round must be 1-{len(match.rounds)} and anchor kill a number from 1.", "error")
                return redirect(same_page())
            anchor_time = f.get("anchor_time", "").strip()
            if anchor_time:
                try:
                    pipeline.parse_ts(anchor_time)
                except ValueError:
                    flash("Anchor time must look like 2:13.4", "error")
                    return redirect(same_page())
            choice = f.get("vod", "")
            vod_path = vod_name = ""
            uploaded = False
            if choice == "upload":
                if not f.get("upload_id"):
                    flash("Choose a video file to upload.", "error")
                    return redirect(same_page())
                dest_dir = store.upload_dir(g.user.id)
                dest_dir.mkdir(parents=True, exist_ok=True)
                try:
                    dest, vod_name = uploads.finish(g.user.id, f["upload_id"], dest_dir)
                except UploadError as e:
                    flash(str(e), "error")
                    return redirect(same_page())
                vod_path, uploaded = str(dest), True
            elif choice == "companion":                    # the clip the companion app cut and uploaded
                from .companion import clip_for
                clip = clip_for(store, g.user.id, match.match_id)
                if clip is None:
                    flash("The Nexus app's clip of this match isn't there anymore.", "error")
                    return redirect(url_for("coach", pid=pid, match_id=match.match_id))
                vod_path, vod_name, uploaded = clip["path"], clip.get("name") or Path(clip["path"]).name, True
            elif choice:
                path = resolve_vod(g.user, choice)
                if path is None:
                    flash("That recording is not in your recordings folder anymore.", "error")
                    return redirect(same_page())
                vod_path, vod_name = str(path), path.name
            opts = {
                "no_llm": bool(f.get("no_llm")),
                "no_minimap": bool(f.get("no_minimap")),
                "team_review": bool(f.get("team_review")),
                "recalibrate": bool(f.get("recalibrate")),
                "uploaded": uploaded,
                "anchor_time": anchor_time,
                "anchor_round": anchor_round,
                "anchor_kill": anchor_kill,
                "llm": picked_model(store),
                # how the coach works for this report; "" = the server's setting (Settings › Ollama)
                "engine": f.get("engine") if f.get("engine") in ("findings", "rounds") else "",
            }
            jid = uuid.uuid4().hex[:12]
            store.create_job(jid, pid, match.match_id, mode, vod_path, vod_name, opts,
                             map_name=match.map_name, started_at_match=match.started_at)
            runner.submit(jid)
            return redirect(url_for("job", jid=jid))

        me = match.players[puuid]
        team = me.team
        summary = {
            "map": match.map_name, "queue": match.queue, "started_at": match.started_at,
            "score": f"{match.team_rounds_won.get(team, 0)}-{match.team_rounds_won.get(match.other_team(team), 0)}",
            "agent": me.agent, "kda": f"{me.kills}/{me.deaths}/{me.assists}", "rounds": len(match.rounds),
        }
        vods, suggested = list_vods(g.user, pipeline.match_end_epoch(match))
        from .companion import clip_for
        companion_clip = clip_for(store, g.user.id, match.match_id)
        if companion_clip:
            suggested = "companion"
        notes = pipeline.read_notes(cfg, match.match_id)
        from .. import replayfile
        return render_template("coach.html", coach_engine=store.get("coach_engine") or "rounds", p=p, match_id=match.match_id, s=summary, vods=vods, companion_clip=companion_clip,
                               has_replay=replayfile.has_replay(pipeline.replays_dir(cfg), match.match_id),
                               replay_source=cfg.replay.source,
                               suggested=suggested, vod_root=vod_root(g.user), notes_count=len(notes),
                               jobs=store.jobs_for_match(pid, match.match_id), active_pid=pid)

    # ------------------------------------------------------------------ notes
    @app.route("/profiles/<int:pid>/notes/<match_id>", methods=["GET", "POST"])
    def notes(pid: int, match_id: str):
        p = get_profile(pid)
        try:
            cfg, match, puuid = _load(p, match_id)
        except (HenrikError, ValueError, requests.RequestException) as e:
            flash(str(e), "error")
            return redirect(url_for("profile", pid=pid))
        if why := pipeline.coachable(match):
            flash(why, "error")
            return redirect(url_for("profile", pid=pid))
        if request.method == "POST":
            data = {int(k.split("_", 1)[1]): v for k, v in request.form.items()
                    if k.startswith("round_") and k.split("_", 1)[1].isdigit()}
            pipeline.write_notes(cfg, match, puuid, data)
            flash("Notes saved. They are used the next time you coach this match, "
                  "and as style examples for your other matches.", "ok")
            if request.form.get("then") == "coach":
                return redirect(url_for("coach", pid=pid, match_id=match_id))
            return redirect(same_page())
        team = match.team_of(puuid)
        own = match.team_rounds_won.get(team, 0)
        opp = match.team_rounds_won.get(match.other_team(team), 0)
        # the coach's line per round from the newest report of this match: shown as a hint, never as the note
        hints: dict[int, str] = {}
        for j in store.jobs_for_match(pid, match.match_id):
            jp = store.resolve(j.json_path) if j.status == "done" else None
            if jp is None:
                continue
            try:
                for r in json.loads(jp.read_text()).get("rounds", []):
                    fb = r.get("feedback") or {}
                    line = fb.get("summary") or (fb.get("key_moment") or {}).get("what") or \
                        next(iter((fb.get("player") or {}).get("mistakes") or []), "")
                    if line:
                        hints[int(r["number"])] = str(line)[:200]
            except (OSError, ValueError, KeyError, TypeError):
                continue
            break
        return render_template("notes.html", p=p, match_id=match.match_id, map=match.map_name,
                               score=f"{own}-{opp}", rounds=pipeline.notes_rounds(match, puuid),
                               existing=pipeline.read_notes(cfg, match.match_id), active_pid=pid, hints=hints, tags=NOTE_TAGS)

    # ------------------------------------------------------------------- jobs
    @app.get("/jobs/<jid>")
    def job(jid: str):
        j = get_job(jid)
        return render_template("job.html", j=j, p=store.profile(j.profile_id), active_pid=j.profile_id,
                               coach_engine=store.get("coach_engine") or "rounds")

    @app.get("/api/jobs/<jid>")
    def job_api(jid: str):
        j = get_job(jid)
        return jsonify(
            status=j.status, error=j.error, log=j.log[-12000:],
            queue_position=store.queue_position(jid) if j.status == "queued" else 0,
            report_url=url_for("job_report", jid=jid) if j.status == "done" else None,
        )

    @app.get("/jobs/<jid>/report")
    def job_report(jid: str):
        j = get_job(jid)
        path = store.resolve(j.html_path) if j.status == "done" else None
        if path is None:
            abort(404)
        html = path.read_text(encoding="utf-8", errors="replace")
        if "</body>" in html:
            # 👍 / 👎 / 🎯 on the coach's lines (reports from 2.22 on), ask the coach, clips
            from .quality import quick_boot as quality_boot      # one-click "this cost the round" labels
            mine = [v for v in read_votes(j.profile_id) if v.get("job") == jid]
            votes = {f"{v['round']}|{v['text']}": v["vote"] for v in mine}
            whys = {f"{v['round']}|{v['text']}": v["why"] for v in mine if v.get("why")}       # 5.27
            boot = json.dumps({"vote_url": url_for("job_vote", jid=jid), "focus_url": url_for("own_focus", pid=j.profile_id),
                               "votes": votes, "whys": whys, "why_list": list(coachratings.WHY.items()),
                               "match": j.map or "this match", "audio": report_audio(j), **report_boot(j),
                               **quality_boot(store, j)}).replace("</", "<\\/")
            tag = (f'<script>window.VALCOACH_FB = {boot};</script>'
                   f'<script src="{url_for("static", filename="report_fb.js")}?v={__version__}"></script>'
                   f'<script src="{url_for("static", filename="report_tools.js")}?v={__version__}"></script>'
                   f'<script src="{url_for("static", filename="report_labels.js")}?v={__version__}"></script>'
                   f'<script src="{url_for("static", filename="report_audio.js")}?v={__version__}"></script>')
            i = html.rfind("</body>")
            html = html[:i] + report_buys(j) + tag + html[i:]
        r = app.response_class(html, mimetype="text/html")
        r.headers["Cache-Control"] = "no-cache"
        return r

    def report_audio(j) -> dict | None:
        """5.147.0: the report as a two-minute text for the browser's voice (assist/spoken.py)."""
        from ..assist.spoken import script
        from ..i18n import tr
        try:
            p, jp = store.profile(j.profile_id), store.resolve(j.json_path)
            rep = json.loads(jp.read_text(encoding="utf-8")) if jp else {}
            a = script(rep, p.language if p else "English", app.extensions["nexus"]["stats"].focus_view(j.profile_id)["now"])
        except Exception:                                 # noqa: BLE001 (the report must open whatever happens)
            app.logger.exception("report audio")
            return None
        if a is None:
            return None
        lang = getattr(g, "lang", None) or "en"
        m = max(1, round(a["seconds"] / 60))
        text = {"listen": f"▶ Listen ({m} min)", "pause": "Pause", "resume": "Go on", "stop": "Stop", "speed": "Speed", "label": "Listen to the report",
                "hint": "The report in short, read by a voice on your device.",
                "novoice": "This device has no voice for the report's language. You can add one in its settings."}
        return {**a, "text": {k: tr(v, lang) if lang != "en" else v for k, v in text.items()}}

    def report_buys(j) -> str:
        """5.126: the team's buys in this match, marked against the numbers at the player's rank."""
        try:
            from ..pipeline import load_match_from_file
            from ..stats import buydecide as bd
            from ..stats import heatmaps as hm
            from ..stats import rank as rk
            sr = app.extensions["nexus"]["stats"]
            f = store.data_dir / "cache" / "matches" / f"{j.match_id}.json"
            t = bd.table(store.data_dir / "cache")
            if not t or not f.exists():
                return ""
            pts, _ = rk.series(rk.RankStore(sr.rank_path(j.profile_id)).load(), sr.games(j.profile_id).rows())
            tier = hm.rank_group(((rk.summary(pts) or {}).get("name") or ""))
            ranks = (hm.nearby(tier) if tier else set(hm.RANKS)) | {""}
            m = load_match_from_file(f)
            marks = [{**x, "line": bd.line(x)} for x in bd.match_marks(m, sr.games(j.profile_id).load().get("puuid") or "", t, ranks)]
            if not marks:
                return ""
            return render_template("_buys_report.html", marks=marks, sm=bd.summary(marks), tier=tier,
                                   url=url_for("buys_page", pid=j.profile_id))
        except Exception as e:                            # noqa: BLE001 (the report must open whatever happens)
            import logging
            logging.getLogger(__name__).info("buys box for %s: %s", j.id, e)
            return ""

    def report_llm(profile, choice: str):
        from ..coach.llm import make_llm
        cfg = store.build_config(profile)
        cfg.llm = choice or ""
        llm = make_llm(cfg)
        llm.check()
        return llm

    def report_discord(j) -> str:
        for t in store.teams_for_user(g.user.id):
            if any(m["pid"] == j.profile_id for m in t.member_list):
                d = t.discord_info
                from ..discord import channel
                if channel(d, "clip"):
                    return channel(d, "clip")
        return ""

    from .report_tools import register as register_report_tools
    report_boot = register_report_tools(app, store, get_job, report_llm, report_discord)

    def votes_file(pid: int) -> Path:
        return store.profile_dir(pid) / "feedback_votes.json"

    def read_votes(pid: int) -> list[dict]:
        try:
            return json.loads(votes_file(pid).read_text()).get("votes", [])
        except (OSError, ValueError):
            return []

    @app.post("/api/jobs/<jid>/vote")
    def job_vote(jid: str):
        """👍 / 👎 on one line of a report: liked lines become examples for later runs, disliked ones what to avoid."""
        j = get_job(jid)
        b = request.get_json(silent=True) or {}
        text = str(b.get("text") or "").strip()[:600]
        if not text or b.get("vote") not in ("up", "down", "none") or b.get("who") not in ("you", "team", "key") \
                or not isinstance(b.get("round"), int) or isinstance(b.get("round"), bool):
            return jsonify(error="bad vote"), 400
        why = b.get("why") if b["vote"] == "down" and b.get("why") in coachratings.WHY else None   # 5.27: why a 👎
        old = next((v for v in read_votes(j.profile_id) if v.get("job") == jid and v.get("round") == b["round"] and v.get("text") == text), None)
        votes = [v for v in read_votes(j.profile_id) if not (v.get("job") == jid and v.get("round") == b["round"] and v.get("text") == text)]
        if b["vote"] != "none":
            meta = {k: old[k] for k in ("model", "engine", "map") if old and k in old} or coachratings.report_meta(store, j)
            votes.append({"job": jid, "match_id": j.match_id, "round": b["round"], "who": b["who"], "text": text,
                          "vote": b["vote"], "t": time.time(), **meta, **({"why": why} if why else {})})
        f = votes_file(j.profile_id)
        f.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_json(f, {"votes": votes[-300:]}, ensure_ascii=False)
        return jsonify(ok=True)

    @app.get("/jobs/<jid>/vod")
    def job_vod(jid: str):
        j = get_job(jid)
        path = store.resolve(j.vod_path)
        if path is None:
            abort(404)
        return send_file(path, conditional=True)   # supports Range requests (seeking)

    # ------------------------------------------------------- the installable app (PWA) and push
    from . import push as _push

    def _report_done(job_id: str, status: str) -> None:
        j, owner = store.job(job_id), store.job_owner(job_id)
        if j is None or owner is None:
            return
        what = f"{j.map} {j.score}".strip() or "your match"
        if status == "done":
            _push.send(store, owner, f"Report ready: {what}", "Tap to open the coaching report.",
                       url=f"/jobs/{job_id}/report", tag=f"job-{job_id}", kind="report")
            from ..stats import experiments as _ex
            _ex.from_report(store.profile_dir(j.profile_id), j.match_id, j.map)   # 5.117: the focus as an experiment
            if j.vod_path:
                def after(j=j):
                    from . import vodshrink
                    from .report_tools import cut_highlights
                    if store.get("auto_clips") != "0":          # 5.00: aces, multi-kills, clutches as clips
                        cut_highlights(store, j)
                    vodshrink.shrink(store, j.id)               # 5.110: then the full app recording goes
                threading.Thread(target=after, daemon=True).start()
        else:
            _push.send(store, owner, "Report failed", (j.error or "")[:120] or "Open the job to see why.",
                       url=f"/jobs/{job_id}", tag=f"job-{job_id}", kind="report")
    runner.on_finish = _report_done

    @app.get("/manifest.webmanifest")
    def manifest():
        icon = lambda n, purpose="any": {"src": url_for("static", filename=f"icons/{n}"), "sizes": n.split("-")[-1].split(".")[0] + "x" + n.split("-")[-1].split(".")[0],  # noqa: E731
                                          "type": "image/png", "purpose": purpose}
        data = {"name": "Nexus", "short_name": "Nexus", "description": "Your Valorant coach: reports, stats, team prep.",
                "id": "/", "start_url": "/", "scope": "/", "display": "standalone", "orientation": "any",
                "background_color": "#121822", "theme_color": "#0e131b",
                "icons": [icon("icon-192.png"), icon("icon-512.png"), icon("maskable-512.png", "maskable")],
                "shortcuts": [{"name": "Home", "url": "/"}]}
        r = app.response_class(json.dumps(data), mimetype="application/manifest+json")
        r.headers["Cache-Control"] = "no-cache"
        return r

    @app.get("/sw.js")
    def service_worker():
        r = app.response_class(render_template("sw.js", version=__version__), mimetype="text/javascript")
        r.headers["Cache-Control"] = "no-cache"
        r.headers["Service-Worker-Allowed"] = "/"
        return r

    @app.get("/offline")
    def offline():
        return render_template("offline.html")

    @app.get("/api/push/key")
    def push_key():
        if not _push.available():
            return jsonify(error="Push isn't installed on the server (pip install -e . adds it)."), 503
        return jsonify(key=_push.keys(store)[0])

    @app.post("/api/push/subscribe")
    def push_subscribe():
        b = request.get_json(silent=True) or {}
        ep, keys = str(b.get("endpoint") or ""), b.get("keys") or {}
        if not ep.startswith("https://") or not isinstance(keys, dict) or not keys.get("p256dh") or not keys.get("auth"):
            return jsonify(error="bad subscription"), 400
        if not _push.outside(ep):                          # 5.160.1: Nexus posts to it: never to a device at home
            return jsonify(error="bad subscription"), 400
        store.add_push_sub(g.user.id, ep, {"p256dh": str(keys["p256dh"])[:200], "auth": str(keys["auth"])[:100]},
                           request.headers.get("User-Agent", ""))
        if not store.get("push_claim"):
            store.set("push_claim", request.host_url.rstrip("/"))       # push services want a contact URL
        return jsonify(ok=True, devices=len(store.push_subs(g.user.id)))

    @app.post("/api/push/unsubscribe")
    def push_unsubscribe():
        b = request.get_json(silent=True) or {}
        store.remove_push_sub(str(b.get("endpoint") or ""), g.user.id)
        return jsonify(ok=True, devices=len(store.push_subs(g.user.id)))

    @app.post("/api/push/test")
    def push_test():
        n = _push.send(store, g.user.id, "Nexus", "Notifications work on this device.", url="/account#app", tag="test", wait=True)
        return jsonify(ok=bool(n), devices=n) if n else (jsonify(error="No device has notifications on."), 400)

    # ------------------------------------------------------- share a report (read-only link)
    @app.post("/jobs/<jid>/share")
    def job_share(jid: str):
        j = get_job(jid)
        if j.status != "done":
            flash("Only finished reports can be shared.", "error")
        elif request.form.get("off"):
            store.update_job(jid, share_token="")
            flash("The share link is off: whoever had it can't open the report any more.", "ok")
        elif not j.share_token:
            store.update_job(jid, share_token=secrets.token_urlsafe(24))
            flash("Share link made: anyone with the link can read this report (no account needed).", "ok")
        return redirect(url_for("job", jid=jid) + "#share")

    @app.get("/share/<token>")
    def shared_report(token: str):
        j = store.job_by_share(token)
        path = store.resolve(j.html_path) if j and j.status == "done" else None
        if path is None:
            abort(404)
        html = path.read_text(encoding="utf-8", errors="replace")
        html = html.replace(f"/jobs/{j.id}/vod", url_for("shared_vod", token=token))
        note = ('<div style="position:sticky;top:0;z-index:50;background:#212b3a;color:#e7ecf3;font:13px/1.4 system-ui,sans-serif;'
                'padding:7px 14px;text-align:center">Shared from nexus: read only.</div>')
        i = html.find("<body>")
        html = html[:i + 6] + note + html[i + 6:] if i >= 0 else note + html
        from .linkpreview import into_html                   # 5.61: the preview in Discord
        m = re.search(r"<title>([^<]{1,200})</title>", html)
        html = into_html(html, (m.group(1) if m else "Coaching report").strip(), "A coaching report shared from Nexus, read only.")
        r = app.response_class(html, mimetype="text/html")
        r.headers["Cache-Control"] = "no-store"
        r.headers["X-Robots-Tag"] = "noindex, nofollow"
        r.headers["Referrer-Policy"] = "no-referrer"
        return r

    @app.get("/share/<token>/vod")
    def shared_vod(token: str):
        j = store.job_by_share(token)
        path = store.resolve(j.vod_path) if j and j.vod_path else None
        if path is None:
            abort(404)
        return send_file(path, conditional=True)

    @app.post("/jobs/<jid>/delete")
    def job_delete(jid: str):
        j = get_job(jid)
        if j.status == "running":
            flash("This report is still being made; wait until it finishes.", "error")
            return redirect(url_for("job", jid=jid))
        runner.delete(jid)
        flash("Report deleted.", "ok")
        return redirect(url_for("profile", pid=j.profile_id))

    @app.post("/jobs/<jid>/retry")
    def job_retry(jid: str):
        j = get_job(jid)
        if j.status in ("error", "done"):
            if err := job_quota_error(g.user.id):
                flash(err, "error")
                return redirect(url_for("job", jid=jid))
            eng = request.form.get("engine")
            if eng in ("findings", "rounds", ""):               # Run again, optionally with the other engine
                o = j.opts
                o["engine"] = eng
                store.update_job(jid, options=json.dumps(o))
            store.update_job(jid, status="queued", log="", error="", started_at="", finished_at="")
            runner.submit(jid)
        return redirect(url_for("job", jid=jid))

    # ------------------------------------------------------------ admin: users
    @app.route("/admin/users", methods=["GET", "POST"])
    @admin_required
    def users():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            pw = request.form.get("password", "")
            vod_dir = request.form.get("vod_dir", "").strip()
            err = validate_username(username) or validate_password(pw)
            if not err and store.user_by_name(username):
                err = "This username is taken."
            if not err:
                err = vod_dir_error(vod_dir)
            if err:
                flash(err, "error")
            else:
                uid = store.create_user(username, pw, is_admin=bool(request.form.get("is_admin")), vod_dir=vod_dir)
                security_log(store, "account_created", uid, detail=f"by {g.user.username}"
                             + (", as admin" if request.form.get("is_admin") else ""))
                store.update_user(uid, display_name=request.form.get("display_name", "").strip()[:40])
                flash(f"Created {username}. Give them the password; they can change it under Account.", "ok")
            return redirect(url_for("users"))
        return render_template("users.html", users=store.users(), usage=store.usage_by_user())

    @app.route("/admin/users/<int:uid>", methods=["GET", "POST"])
    @admin_required
    def user_edit(uid: int):
        u = store.user(uid)
        if u is None:
            abort(404)
        if request.method == "POST":
            f = request.form
            is_admin = bool(f.get("is_admin"))
            disabled = bool(f.get("disabled"))
            vod_dir = f.get("vod_dir", "").strip()
            errors = []
            if u.id == g.user.id and (not is_admin or disabled):
                errors.append("You can't remove your own admin rights or disable yourself.")
            if u.is_admin and (not is_admin or disabled) and store.admin_count() <= 1:
                errors.append("There must be at least one active admin.")
            if e := vod_dir_error(vod_dir):
                errors.append(e)
            new_pw = f.get("new_password", "")
            if new_pw and (e := validate_password(new_pw)):
                errors.append(e)
            for e in errors:
                flash(e, "error")
            if not errors:
                perms = {x for x in (u.perms or "").split(",") if x and x not in ("overview", "claude", "update")} | \
                    ({"overview"} if f.get("perm_overview") else set()) | ({"claude"} if f.get("perm_claude") else set())
                if f.get("perm_update"):                           # 5.120: Update now; the button is on the overview
                    perms |= {"update", "overview"}
                if "update" in perms - set((u.perms or "").split(",")):
                    security_log(store, "perm_changed", u, detail=f"may update Nexus, by {g.user.username}")
                store.update_user(uid, is_admin=int(is_admin), disabled=int(disabled), vod_dir=vod_dir, perms=",".join(sorted(perms)))
                if bool(u.is_admin) != is_admin:                   # 5.8: the security log
                    security_log(store, "admin_changed", u, detail=("made admin" if is_admin else "admin rights taken")
                                 + f" by {g.user.username}")
                if bool(u.disabled) != disabled:
                    security_log(store, "user_disabled", u, detail=("disabled" if disabled else "enabled again")
                                 + f" by {g.user.username}")
                if new_pw:
                    security_log(store, "password_changed", u, detail=f"set by {g.user.username}")
                    key = store.set_password(uid, new_pw)
                    if uid == g.user.id:
                        session["sk"] = key
                flash(f"Saved {u.username}.", "ok")
                return redirect(url_for("users"))
            return redirect(url_for("user_edit", uid=uid))
        return render_template("user_edit.html", u=u, usage=store.usage_by_user().get(uid, {}))

    @app.post("/admin/users/<int:uid>/delete")
    @admin_required
    def user_delete(uid: int):
        u = store.user(uid)
        if u is None:
            abort(404)
        if u.id == g.user.id:
            flash("You can't delete your own account.", "error")
            return redirect(url_for("user_edit", uid=uid))
        if any(j.status == "running" for p in store.profiles(uid) for j in store.jobs(p.id, 1000)):
            flash(f"{u.username} has a report being made right now; try again when it's done.", "error")
            return redirect(url_for("user_edit", uid=uid))
        delete_user_data(uid)
        flash(f"Deleted {u.username} and their whole workspace.", "ok")
        return redirect(url_for("users"))

    # --------------------------------------------------------------- settings
    SETTINGS_PAGES = ("data", "coach", "video", "server", "connections")       # 5.123: Settings, one topic per page
    @app.route("/settings", methods=["GET", "POST"])
    @admin_required
    def settings():
        if request.method == "POST":
            f = request.form
            errors = []
            if f.get("henrik_api_key", "").strip():
                store.set("henrik_api_key", f["henrik_api_key"].strip())
                history_cache.clear()
            if f.get("clear_api_key"):
                store.set("henrik_api_key", "")
            if "discord_app_id" in f:                      # 4.98: the Discord app (bot): buttons and commands
                from ..discordbot import snowflake
                aid, pk = f.get("discord_app_id", "").strip(), f.get("discord_public_key", "").strip().lower()
                if aid and not snowflake(aid):
                    errors.append("Discord application ID: the number on the app's General Information page")
                elif pk and not re.fullmatch(r"[0-9a-f]{64}", pk):
                    errors.append("Discord public key: the 64 characters on the app's General Information page")
                else:
                    store.set("discord_app_id", aid)
                    store.set("discord_public_key", pk)
                if f.get("discord_bot_token", "").strip():
                    store.set("discord_bot_token", f["discord_bot_token"].strip())
                if f.get("clear_discord_token"):
                    store.set("discord_bot_token", "")
                if f.get("discord_client_secret", "").strip():           # 5.14: log in with Discord
                    store.set("discord_client_secret", f["discord_client_secret"].strip())
                if f.get("clear_discord_secret"):
                    store.set("discord_client_secret", "")
            numeric = {
                "ollama_temperature": (float, 0, 2), "ollama_num_ctx": (int, 2048, 262144),
                "ollama_parallel": (int, 1, 64), "ollama_timeout_s": (int, 10, 3600),
                "sample_fps": (float, 0.5, 30), "workers": (int, 1, 8),
                "max_upload_gb": (float, 0.1, 64), "max_jobs_per_user": (int, 1, 50),
            }
            for key, (conv, lo, hi) in numeric.items():
                if key not in f:                          # 5.123: each Settings page posts only its own fields
                    continue
                raw = f.get(key, "").strip()
                try:
                    val = conv(raw)
                    if not lo <= val <= hi:
                        raise ValueError
                    store.set(key, str(val))
                except ValueError:
                    errors.append(f"{key}: must be between {lo} and {hi}")
            if "ollama_think" in f and f.get("ollama_think", "") in ("", "off", "on"):
                store.set("ollama_think", f.get("ollama_think", ""))
            if f.get("coach_engine") in ("rounds", "findings"):                 # 5.11
                store.set("coach_engine", f["coach_engine"])
                store.set("coach_tools", "1" if f.get("coach_tools") else "0")          # 5.154.0: on the same page
            for key in ("ollama_url", "ollama_model", "henrik_base_url"):
                if f.get(key, "").strip():
                    store.set(key, f[key].strip())
            for key in ("minimap_roi", "killfeed_roi"):
                if key not in f:
                    continue
                try:
                    store.set(key, ", ".join(str(v) for v in parse_roi(f.get(key, ""))))
                except ValueError as e:
                    errors.append(f"{key}: {e}")
            if f.get("_page", "server") == "server":      # the Server page (a form without a page: as before 5.123)
                store.set("allow_signup", "1" if f.get("allow_signup") else "0")
            if "backup_keep" in f:
                store.set("status_public", "1" if f.get("status_public") else "0")      # 5.90
            if "backup_keep" in f:                      # Backups
                store.set("backup_on", "1" if f.get("backup_on") else "0")
                if f.get("backup_before_update") in ("always", "day", "never"):           # 5.108
                    store.set("backup_before_update", f["backup_before_update"])
                bd = f.get("backup_dir", "").strip()
                if bd and (why := _backups.check_folder(bd, store.data_dir)):
                    errors.append(why)
                else:
                    store.set("backup_dir", bd)
                try:
                    store.set("backup_keep", str(max(1, min(365, int(f.get("backup_keep") or 14)))))
                except ValueError:
                    errors.append("Backups to keep: a number")
                rm = f.get("backup_remote", "").strip()                    # 5.57: the off-site copy
                if rm and _backups.remote_kind(rm) is None:
                    errors.append("Off-site copy: an rclone remote (name:folder) or an SSH target (user@host:/folder).")
                else:
                    store.set("backup_remote", rm)
            # Claude (optional)
            if f.get("claude_api_key", "").strip():
                store.set("claude_api_key", f["claude_api_key"].strip())
            if f.get("clear_claude_key"):
                store.set("claude_api_key", "")
            if "claude_models" in f:
                names = [m.strip() for m in f.get("claude_models", "").split(",") if m.strip()]
                if all(re.fullmatch(r"claude-[a-z0-9.-]{2,60}", m) for m in names):
                    store.set("claude_models", ", ".join(names))
                else:
                    errors.append("Claude models: names like claude-sonnet-5-5, comma separated")
            if "claude_budget_usd" in f:
                try:
                    b = float(f.get("claude_budget_usd") or 0)
                    if not 0 <= b <= 100000:
                        raise ValueError
                    store.set("claude_budget_usd", f"{b:g}")
                except ValueError:
                    errors.append("Claude budget: a number of US$ (0 = no limit)")
            if "llm_auto" in f:
                store.set("claude_fallback", "1" if f.get("claude_fallback") else "0")
                if f["llm_auto"] in {c["value"] for c in model_choices(store, g.user)}:
                    store.set("llm_auto", f["llm_auto"])
            if "search_provider" in f:                   # Web search
                from ..coach.websearch import PROVIDERS
                sp = f.get("search_provider", "")
                su = f.get("searxng_url", "").strip().rstrip("/")
                if su and not re.fullmatch(r"https?://[^\s/]+(/[^\s]*)?", su):
                    errors.append("SearXNG URL: the full address, e.g. http://10.0.0.5:8080")
                else:
                    store.set("searxng_url", su)
                for key, val, label in (("search_provider", sp, "Web search"), ("search_backup", f.get("search_backup", ""), "Backup search")):
                    if val not in PROVIDERS:
                        continue
                    if val == "searxng" and not su:
                        errors.append(f"{label}: enter your SearXNG URL first.")
                    elif val == "claude" and not store.get("claude_api_key"):
                        errors.append(f"{label} with Claude needs the Anthropic API key (Claude section).")
                    else:
                        store.set(key, val)
            if f.get("youtube_api_key", "").strip():
                store.set("youtube_api_key", f["youtube_api_key"].strip())
            if f.get("clear_youtube_key"):
                store.set("youtube_api_key", "")
            if f.get("replay_source") in ("replay", "vod"):          # Replay files (4.9)
                store.set("replay_source", f["replay_source"])
            if "vrfkit_path" in f:
                vp = f.get("vrfkit_path", "").strip()
                if vp and ("\n" in vp or len(vp) > 400):
                    errors.append("vrfkit: the full path of the program, e.g. /home/user/.cargo/bin/vrfkit")
                else:
                    store.set("vrfkit_path", vp)
            if "comp_rules_yaml" in f:                                # map rules for team comps (4.9)
                from ..stats.comprules import DEFAULT_RULES, parse_rules
                text = f.get("comp_rules_yaml", "").replace("\r\n", "\n")
                if f.get("reset_comp_rules") or text.strip() == DEFAULT_RULES.read_text().strip():
                    store.set("comp_rules_yaml", "")
                else:
                    try:
                        parse_rules(text)
                        store.set("comp_rules_yaml", text)
                    except Exception as e:
                        errors.append(f"Map rules for comps: {e}")
            if "pros_yaml" in f:
                from ..stats.style import DEFAULT_PROS, load_pros
                text = f.get("pros_yaml", "").replace("\r\n", "\n")
                if f.get("reset_pros") or text.strip() == DEFAULT_PROS.read_text().strip():
                    store.set("pros_yaml", "")
                else:
                    try:
                        load_pros(text)
                        store.set("pros_yaml", text)
                    except Exception as e:
                        errors.append(f"Pro players: {e}")
            for e in errors:
                flash(e, "error")
            if not errors:
                msg = "Settings saved."
                if int(store.get("workers")) != runner.workers:
                    msg += " Restart Nexus to apply the new number of parallel jobs."
                flash(msg, "ok")
            return redirect(url_for("settings", page=f.get("_page") if f.get("_page") in SETTINGS_PAGES else None))
        models, ollama_error = ollama_models()
        s = store.settings()
        from ..stats.style import DEFAULT_PROS
        from ..stats.comprules import DEFAULT_RULES
        from ..coach.websearch import PROVIDERS as search_providers
        from .. import replayfile
        dapp = {"app_id": store.get("discord_app_id") or "", "public_key": store.get("discord_public_key") or "",
                "token": bool(store.get("discord_bot_token")), "endpoint": request.host_url.rstrip("/") + "/api/discord/interactions"}
        page = request.args.get("page") if request.args.get("page") in SETTINGS_PAGES else "data"   # 5.123
        return render_template("settings.html", page=page, s=s, key_set=bool(s["henrik_api_key"]), search_providers=search_providers, dapp=dapp,
                               rules_text=s["comp_rules_yaml"] or DEFAULT_RULES.read_text(), rules_custom=bool(s["comp_rules_yaml"]),
                               vrfkit_found=replayfile.vrfkit_path(s["vrfkit_path"]),
                               replays_n=len(replayfile.stored(store.data_dir / "replays")),
                               yt_hint=("…" + s["youtube_api_key"][-4:]) if s["youtube_api_key"] else "",
                               pros_text=s["pros_yaml"] or DEFAULT_PROS.read_text(), pros_custom=bool(s["pros_yaml"]),
                               key_hint=("…" + s["henrik_api_key"][-4:]) if s["henrik_api_key"] else "",
                               models=models, ollama_error=ollama_error, running_workers=runner.workers,
                               claude_hint=("…" + s["claude_api_key"][-4:]) if s["claude_api_key"] else "",
                               claude_month=claude_month_cost(), auto_choices=model_choices(store, g.user),
                               backups=_backups.list_backups(store)[:5], backup_last=_backups.last(store),
                               backup_verify=_backups.last_verify(store), backup_remote_last=_backups.last_remote(store),
                               mailcfg={k: store.get(k) or "" for k in ("smtp_host", "smtp_port", "smtp_user", "smtp_password",
                                                                        "smtp_from", "smtp_security")},
                               backup_folder=str(_backups.backup_dir(store)),
                               restore_players=[p for u in store.users() for p in store.profiles(u.id)],
                               restore_teams=store.all_teams())

    @app.post("/settings/backup-now")
    @admin_required
    def backup_now():
        res = _backups.run(store)
        flash(f"Backup saved: {res['file']} ({res['size'] / 1048576:.1f} MB)." if res["ok"] else f"Backup failed: {res['error']}",
              "ok" if res["ok"] else "error")
        return redirect(url_for("settings", page="server") + "#backup")

    @app.post("/settings/restore-part")
    @admin_required
    def backup_restore_part():
        """5.90: one player or one team back from a backup (a fresh backup is made first)."""
        kind, _, raw = request.form.get("what", "").partition(":")
        try:
            oid = int(raw)
        except ValueError:
            oid = 0
        res = _backups.restore_part(store, request.form.get("name", ""), kind, oid) if oid else {"ok": False, "error": "pick one"}
        flash(f"Back from {request.form.get('name')}: {res['docs']} documents and {res['files']} files. "
              "The backup made just before has the state from before, if you need it." if res["ok"] else f"Not restored: {res['error']}",
              "ok" if res["ok"] else "error")
        return redirect(url_for("settings", page="server") + "#restore-part")

    @app.post("/settings/test/<what>")
    @admin_required
    def settings_test(what: str):
        """'Test' buttons: does the saved key / model work? (Never echoes the key.)"""
        try:
            if what == "henrik":
                from ..henrik import HenrikClient, HenrikError
                key = store.get("henrik_api_key")
                if not key:
                    return jsonify(ok=False, msg="No key saved yet.")
                cl = HenrikClient(key, store.data_dir / "cache", store.get("henrik_base_url"), max_retries=0)
                ps = store.profiles(g.user.id)
                try:
                    if ps:
                        cl._get(f"/valorant/v1/account/{ps[0].name}/{ps[0].tag}")
                        return jsonify(ok=True, msg=f"Works: found {ps[0].riot_id}.")
                    cl._get("/valorant/v1/status/eu")
                    return jsonify(ok=True, msg="Works: HenrikDev answered.")
                except HenrikError as e:              # fixed messages: the raw error goes to the server log
                    app.logger.info("HenrikDev key test: %s", e.detail)
                    if e.status in (401, 403):
                        return jsonify(ok=False, msg="The key was refused (HTTP 401/403).")
                    if e.status == 429:
                        return jsonify(ok=False, msg="HenrikDev is rate limiting this key right now: try again in a minute.")
                    if e.status == 404:
                        return jsonify(ok=False, msg="The key works, but HenrikDev didn't find your first player (check the name and tag).")
                    return jsonify(ok=False, msg="HenrikDev answered with an error (details in the server log).")
            if what == "vrfkit":
                from .. import replayfile
                path = replayfile.vrfkit_path(store.get("vrfkit_path"))
                err = replayfile.check_vrfkit(path)
                if err:
                    return jsonify(ok=False, msg=err)
                n = len(replayfile.stored(store.data_dir / "replays"))
                return jsonify(ok=True, msg=f"Works: {path}. Replay files on the server: {n}.")
            if what == "claude":
                key = store.get("claude_api_key")
                if not key:
                    return jsonify(ok=False, msg="No key saved yet.")
                r = requests.get("https://api.anthropic.com/v1/models", timeout=15,
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01"})
                if r.status_code == 200:
                    have = {m.get("id") for m in r.json().get("data", [])}
                    offered = [m.strip() for m in store.get("claude_models").split(",") if m.strip()]
                    missing = [m for m in offered if have and m not in have]
                    return jsonify(ok=not missing, msg="Works: the key was accepted." +
                                   (f" Not available to this key: {', '.join(missing)}." if missing else ""))
                return jsonify(ok=False, msg="The key was refused." if r.status_code in (401, 403) else f"Anthropic answered HTTP {r.status_code}.")
            if what == "search":
                from ..coach import websearch as ws
                if not ws.provider(store):
                    return jsonify(ok=False, msg="Web search is off (or its URL / key is missing).")
                parts = []                                              # each search on its own line
                for which, role in ((ws.provider(store), "main"), (ws.backup(store), "backup")):
                    if not which:
                        continue
                    name = ws.PROVIDERS[which].split(" (")[0]
                    try:
                        hits = ws._one(store, which)("Valorant patch notes", 3)
                        parts.append({"ok": bool(hits), "role": role,
                                      "msg": f"{name}: works, {len(hits)} results" if hits else f"{name}: answered, but found nothing"})
                    except ws.SearchError as e:
                        app.logger.info("search test: %s", e)
                        parts.append({"ok": False, "role": role, "msg": ws.describe(e)})
                ok = any(x["ok"] for x in parts)
                return jsonify(ok=ok, parts=parts, msg=" · ".join(x["msg"] for x in parts)[:300])
            if what == "ollama":
                from ..coach.ollama import ModelMissing, Ollama, OllamaUnreachable
                model = store.get("ollama_model")
                try:
                    Ollama(store.get("ollama_url"), model).check()
                except OllamaUnreachable:
                    return jsonify(ok=False, msg="Ollama isn't reachable at that URL.")
                except ModelMissing:
                    return jsonify(ok=False, msg=f"The model {model} isn't installed in Ollama (run: ollama pull {model}).")
                return jsonify(ok=True, msg=f"Works: {model} is installed.")
        except requests.Timeout:
            return jsonify(ok=False, msg="Not reachable (timed out).")
        except requests.RequestException:
            return jsonify(ok=False, msg="Not reachable (no connection).")
        except Exception:
            app.logger.exception("settings test %s", what)
            return jsonify(ok=False, msg="The test failed (details in the server log).")
        abort(404)

    @app.errorhandler(403)
    def forbidden(_):
        return render_template("error.html", error_page=True, code=403, msg="You can't do this here: it's for admins or the team owner."), 403

    @app.errorhandler(405)
    def wrong_method(e):
        """5.153.1: the address of a button, opened as a page (typed in, or reloaded)."""
        allow = {"Allow": ", ".join(sorted(e.valid_methods or ()))}
        if request.path.startswith("/api/"):
            return jsonify(error="Method not allowed."), 405, allow
        return render_template("error.html", error_page=True, code=405, msg="This address belongs to a button and can't be opened as a page."), 405, allow

    @app.errorhandler(413)
    def too_large(_):
        return render_template("error.html", error_page=True, code=413, msg="This request is too big."), 413

    def api_rate_ok(token: str) -> bool:
        """5.53: at most API_RATE requests a minute per access token (kept in memory, per worker)."""
        import hashlib
        import time as _t
        k = hashlib.sha256(token.encode()).hexdigest()[:16]
        now = int(_t.time() // 60)
        with _api_rate_lock:
            w, n = _api_rate.get(k, (now, 0))
            if w != now:
                w, n = now, 0
            if n >= API_RATE:
                return False
            _api_rate[k] = (w, n + 1)
            if len(_api_rate) > 5000:
                _api_rate.clear()
        return True

    @app.errorhandler(404)
    def not_found(_):
        if request.path.startswith("/api/v1/"):              # 5.48: scripts get JSON
            return jsonify(error="Not found."), 404
        return render_template("error.html", error_page=True, code=404, msg="Not found."), 404

    @app.errorhandler(500)
    def server_error(_):
        # the details are in the server log (journalctl -u nexus / docker compose logs)
        from .ops import note_error
        note_error(store)                                     # 5.57: counted for the health checks and the alerts
        return render_template("error.html", error_page=True, code=500,
                               msg="Something went wrong on the server. Try again; if it keeps happening, check the server log."), 500

    from .stats_views import register as register_stats
    register_stats(app, store, stats_runner, get_profile)
    from .compare import register as register_compare        # 5.113: two players side by side
    register_compare(app, store, stats_runner, app.extensions["nexus"]["view_profile"])
    from .roundpage import register as register_roundpage     # 5.143.0: one round, from any tip
    register_roundpage(app, store, stats_runner, app.extensions["nexus"]["view_profile"])
    from .companion import register as register_companion
    register_companion(app, store, uploads, check_login)
    from .replays import register as register_replays
    register_replays(app, store, uploads, get_profile)
    from .gamelog import register as register_gamelog       # 4.90: matches from VALORANT's log (custom games)
    register_gamelog(app, store)
    from .inbox import register as register_inbox            # 4.92: the bell, also for the Nexus app
    register_inbox(app, store)
    from .overview import register as register_overview
    register_overview(app, store, started_at)
    from .apphealth import register as register_apphealth   # 5.00: app status, recording checklist, storage
    register_apphealth(app, store, admin_required)
    from .usability import register as register_usability   # 5.1: getting started
    register_usability(app, store)
    from .ops import register as register_ops                # 5.2: health, restore test, exports
    register_ops(app, store, admin_required)
    from .accounts import register as register_accounts      # 5.5: reset, invites, the setup wizard
    register_accounts(app, store, admin_required, log_in)
    register_two_factor(app, store, admin_required, log_in)  # 5.6: two-factor login
    register_security(app, store, admin_required)           # 5.8: the security log, two-factor for admins
    from .online import register as register_online
    register_online(app, store)                              # 5.42: who's online
    from .reaction import register as register_reaction
    register_reaction(app, store, app.extensions["nexus"]["stats"], app.extensions["nexus"]["view_profile"])   # 5.55
    from .weekmail import register as register_weekmail
    register_weekmail(app, store, app.extensions["nexus"]["stats"])   # 5.59: your week by email
    from .apitokens import register as register_apitokens
    register_apitokens(app, store)                           # 5.48: personal access tokens (read only)
    from .teamlog import register as register_teamlog
    register_teamlog(app, store, app.extensions["nexus"]["get_team"])   # 5.48: the team's history
    from .vodroom import register as register_vodroom
    register_vodroom(app, store, app.extensions["nexus"]["get_team"])   # 5.119: watch a recording together
    from .security import install_headers
    install_headers(app)                                     # 5.39: security headers on every answer
    from .quality import register as register_quality       # label matches, score the coach
    register_quality(app, store, get_job)
    from .alerts import register as register_alerts          # 5.13: tell the admins when something breaks
    register_alerts(app, store, admin_required)
    from .passkeys import register as register_passkeys       # 5.14: passkeys
    register_passkeys(app, store, log_in)
    from .discordlogin import configured as discord_login_on, register as register_discord_login
    register_discord_login(app, store, log_in)                # 5.14: log in with Discord
    from .accountdelete import register as register_account_delete
    register_account_delete(app, store, runner)               # 5.24: delete your own account
    riotcheck.register(app, store)
    from .linkpreview import register as register_linkpreview
    register_linkpreview(app)                                # 5.61: link previews                            # 5.24.1: the Riot ID check in the player form
    app.jinja_env.globals["discord_login_on"] = lambda: discord_login_on(store)
    def start_background() -> None:
        """The scheduler: weekly letters, nightly syncs, the ticks (reminders, backups, Discord…). Runs in the web
        app, or with NEXUS_WORKER=external in `nexus worker` (5.10)."""
        from . import backup as _backup
        app.extensions["nexus"].setdefault("ticks", []).append(lambda: _backup.tick(store))
        if "match_window" in app.extensions["nexus"]:
            from . import push as _push2
            app.extensions["nexus"]["ticks"].append(lambda: _push2.match_day_tick(store, app.extensions["nexus"]["match_window"]))
        stats_runner.start_scheduler(app.extensions["nexus"]["weekly_job"], app.extensions["nexus"]["nightly_job"],
                                     extra=app.extensions["nexus"].get("ticks", []))
    app.extensions["nexus"]["start_background"] = start_background
    app.extensions["nexus"]["worker_elsewhere"] = worker_elsewhere
    if start_workers and not worker_elsewhere:
        start_background()
    return app


CHANGELOG_PER_PAGE = 25
_CHANGELOG_CACHE: dict = {}


def _changelog() -> list[dict]:
    """CHANGELOG.md -> [{version, items: [{text, sub: [html]}]}] (a tiny Markdown subset: headings, bullets with one
    level of sub-bullets ("  - "), **bold**, *italic*, `code`; indented lines continue the bullet above).
    5.131.0: read again only when the file changed (it's over 300 KB)."""
    p = Path(__file__).resolve().parents[2] / "CHANGELOG.md"
    try:
        st = p.stat()
    except OSError:
        return []
    key = (st.st_mtime_ns, st.st_size)
    if _CHANGELOG_CACHE.get("key") != key:
        _CHANGELOG_CACHE.update(key=key, versions=_parse_changelog(p))
    return _CHANGELOG_CACHE["versions"]


def _parse_changelog(p: Path) -> list[dict]:
    import html
    import re
    out, cur = [], None
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            cur = {"version": line[3:].strip(), "items": []}
            out.append(cur)
        elif cur is None or not line.strip():
            continue
        elif line.startswith("- "):
            cur["items"].append({"text": line[2:].strip(), "sub": []})
        elif not cur["items"]:
            continue
        elif re.match(r"^ {2,3}- ", line):
            cur["items"][-1]["sub"].append(line.strip()[2:].strip())
        elif line.startswith("    ") and cur["items"][-1]["sub"]:
            cur["items"][-1]["sub"][-1] += " " + line.strip()
        elif line.startswith("  "):
            cur["items"][-1]["text"] += " " + line.strip()

    def fmt(i: str) -> str:
        return re.sub(r"\*([^*]+)\*", r"<i>\1</i>",
                      re.sub(r"`([^`]+)`", r"<code>\1</code>", re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", html.escape(i))))
    for v in out:
        v["items"] = [{"text": fmt(i["text"]), "sub": [fmt(x) for x in i["sub"]]} for i in v["items"]]
    return out


def lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def serve(app: Flask, host: str = "0.0.0.0", port: int = 10070) -> None:
    shown = lan_ip() if host in ("0.0.0.0", "") else host
    from .. import __version__
    print(f"Nexus {__version__} web is running: http://{shown}:{port}  (Ctrl+C to stop)", flush=True)
    print(f"code: {Path(__file__).resolve().parent.parent}", flush=True)
    try:
        from waitress import serve as wserve
    except ImportError:
        app.run(host=host, port=port, threaded=True)
        return
    # waitress buffers bodies in the temp dir; /tmp is often a small RAM disk
    tempfile.tempdir = str(app.extensions["nexus"]["uploads"].dir)
    # 5.160.1: waitress dropped the reverse proxy's X-Forwarded-* headers by default, so Nexus never learned that the page is
    # https. security.Forwarded decides itself which proxy to believe (only this machine or the LAN).
    wserve(app, host=host, port=port, threads=8, channel_timeout=900, max_request_body_size=MAX_REQUEST_BYTES,
           clear_untrusted_proxy_headers=False)
