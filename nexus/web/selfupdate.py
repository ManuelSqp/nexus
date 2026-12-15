"""One-click update (Settings › Update and Admin › Server, admins only): the same as the weekly automatic update
(nexus/self_update.py: only releases, a vX.Y.Z tag on main; a backup first, fast-forward only, a start check, back to
the version before if anything fails), then a restart of the service. Roll back goes to the version before the last
update made here.

The restart needs one line in sudoers (sudo visudo -f /etc/sudoers.d/nexus), for the user the service runs as (the page shows it with the right user name):
    <user> ALL=(root) NOPASSWD: /usr/bin/systemctl restart nexus
Without it the update is installed and Nexus says to restart it by hand. Every command is fixed (no input from the
page goes into one)."""
from __future__ import annotations

import getpass
import subprocess
import sys
import threading
import time
from pathlib import Path

from flask import abort, flash, g, redirect, render_template, request, url_for

from .. import __version__

ROOT = Path(__file__).resolve().parents[2]
SUDOERS = "{user} ALL=(root) NOPASSWD: /usr/bin/systemctl restart nexus"


def sudoers() -> str:
    """The sudoers line for the user this server runs as."""
    try:
        user = getpass.getuser()
    except (OSError, KeyError):                 # no name for this uid (some containers)
        user = "<user>"
    return SUDOERS.format(user=user)
RESTART = ["sudo", "-n", "systemctl", "restart", "nexus"]
_busy = threading.Lock()


def run(args: list[str], log, timeout: int = 600) -> bool:
    log("$ " + " ".join(args))
    try:
        r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        log(f"  ✗ {e.__class__.__name__}")
        return False
    for line in (r.stdout + r.stderr).strip().splitlines()[-12:]:
        log("  " + line[:200])
    return r.returncode == 0


def head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=10, check=False).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def register(app, store) -> None:
    def log_to(key: str):
        lines: list[str] = []

        def log(msg: str) -> None:
            lines.append(f"{time.strftime('%H:%M:%S')} {msg}")
            store.set(key, "\n".join(lines[-80:]))
        return log

    def work(act: str) -> None:
        log = log_to("update_log")
        try:
            if act == "update":
                from .. import self_update as su
                prev = head()
                log("Looking for a new release (a vX.Y.Z tag on main)…")
                st = su.run(ROOT, store.data_dir, __version__, store=store)
                log(f"{'✗' if st.get('error') else '✓'} {st.get('result')}" + (f": {st['error']}" if st.get("error") else ""))
                if not str(st.get("result", "")).startswith("updated to"):
                    return
                store.set("update_prev", prev)
                (store.data_dir / su.RESTART_FLAG).unlink(missing_ok=True)     # restarted right here
                log("✓ Installed. Restarting…")
                if not run(RESTART, log, 60):
                    log("! Restart it by hand (sudo systemctl restart nexus), or add the sudoers line shown on this page.")
                return
            else:
                prev = store.get("update_prev") or ""
                if not prev or not run(["git", "reset", "--keep", prev], log):
                    log("✗ Couldn't roll back.")
                    return
                store.set("update_prev", "")
            if not run([sys.executable, "-m", "pip", "install", "--quiet", "-e", "."], log, 1200):
                log("✗ Installing failed: see above. Roll back if Nexus doesn't start.")
                return
            log("✓ Installed. Restarting…")
            if not run(RESTART, log, 60):
                log("! Restart it by hand (sudo systemctl restart nexus), or add the sudoers line shown on this page.")
        finally:
            _busy.release()

    @app.route("/settings/demo", methods=["GET", "POST"])
    def settings_demo():
        """5.72: a demo team with sample data (nexus/demo.py), and taking it away again."""
        import json as _json
        from .. import demo
        if not g.user.is_admin:
            abort(403)
        try:
            cur = _json.loads(store.get("demo") or "{}")
        except ValueError:
            cur = {}
        if request.method == "POST":
            if request.form.get("act") == "create" and not cur.get("tid"):
                tid = demo.create(store, app.extensions["nexus"]["stats"], g.user.id)
                flash("Demo team made: it's in your teams. Remove it here when you're done.", "ok")
                return redirect(url_for("team", tid=tid))
            if request.form.get("act") == "remove":
                demo.remove(store)
                flash("Demo removed.", "ok")
            return redirect(url_for("settings_demo"))
        return render_template("settings_demo.html", cur=cur)

    @app.route("/settings/update", methods=["GET", "POST"])
    def settings_update():
        if not g.user.is_admin:
            abort(403)
        if request.method == "POST":
            act = request.form.get("act")
            if act not in ("update", "rollback"):
                abort(400)
            if not (ROOT / ".git").exists():
                flash("This Nexus isn't a git checkout: update it the way it was installed.", "error")
            elif not _busy.acquire(blocking=False):
                flash("An update is already running.", "error")
            else:
                th = threading.Thread(target=work, args=(act,), daemon=True)
                th.start()
                if app.testing:
                    th.join(60)
                flash("Updating: this page shows how it goes." if act == "update" else "Rolling back.", "ok")
            return redirect(request.form.get("back") == "overview" and url_for("overview") or url_for("settings_update"))
        from .. import self_update as su
        return render_template("settings_update.html", version=__version__, commit=head(), log=store.get("update_log") or "",
                               prev=store.get("update_prev") or "", sudoers=sudoers(), git=(ROOT / ".git").exists(),
                               busy=_busy.locked(), auto=su.state(store.data_dir), timer=su.timer())
