"""Update now (Settings › Update and Admin › Server; admins, and since 5.120 users with the "update" permission). The web app runs in a sandbox (deploy/nexus.service:
the code is read-only, no sudo), so it doesn't update itself: it leaves data/.update-requested, and
deploy/nexus-self-update.path starts nexus-self-update.service right away, which installs the newest release
(nexus/self_update.py: only a vX.Y.Z tag on main, a backup first, a start check, back to the version before if
anything fails) and restarts Nexus. The same service runs once a week by its timer."""
from __future__ import annotations

import subprocess
from pathlib import Path

from flask import abort, flash, g, redirect, render_template, request, url_for

from .. import __version__

ROOT = Path(__file__).resolve().parents[2]


def head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=10, check=False).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def register(app, store) -> None:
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
        from .. import self_update as su
        if not g.user.can("update"):                  # 5.120: admins, or a user an admin allowed to update
            abort(403)
        watch = su.unit(su.WATCH)
        if request.method == "POST":
            if request.form.get("act") != "update":
                abort(400)
            if not (ROOT / ".git").exists():
                flash("This Nexus isn't a git checkout: update it the way it was installed.", "error")
            elif not watch.get("active"):
                flash("Update now needs the update service on the server: sudo deploy/install-services.sh "
                      "nexus-self-update, then sudo systemctl enable --now nexus-self-update.path", "error")
            else:
                su.request(store.data_dir, g.user.username)
                flash("Update requested: it starts within seconds. If there's a new release, Nexus restarts "
                      "(a few seconds); reload then.", "ok")
            return redirect(url_for("overview") if request.form.get("back") == "overview" else url_for("settings_update"))
        return render_template("settings_update.html", version=__version__, commit=head(), git=(ROOT / ".git").exists(),
                               auto=su.state(store.data_dir), timer=su.timer(), watch=watch,
                               pending=su.progress(store.data_dir))
