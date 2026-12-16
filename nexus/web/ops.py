"""5.2: running Nexus. The health page (every check in one list, ok / warn / bad), /healthz for an uptime monitor,
the backup restore test and downloading a backup (admins), and "Download my data" for everyone (Account)."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
import zipfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from flask import abort, flash, g, jsonify, redirect, render_template, send_file, url_for

from . import backup as bk

EXPORT_FILE_MAX = 25 * 1024 ** 2          # bigger single files (videos, raw caches) stay out of the export
EXPORT_SKIP_SUFFIX = {".mp4", ".mkv", ".mov", ".webm", ".part", ".tmp", ".vrf", ".moved"}
TICK_OK_S = 15 * 60                       # the scheduler ticks every 5 min
BACKUP_OK_S = 36 * 3600
VERIFY_OK_S = 8 * 86400


def _age(s: float) -> str:
    s = max(0, int(s))
    if s < 3600:
        return f"{max(1, s // 60)} min ago"
    if s < 2 * 86400:
        return f"{s // 3600} h ago"
    return f"{s // 86400} days ago"


ERRORS_BAD = 5            # 5.57: server errors in an hour before the admins hear about it
REPORTS_BAD = 3           # failed reports in 6 hours
ERRORS_KEEP = 200


def _ts(iso: str | None) -> float:
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except (ValueError, TypeError):
        return 0.0


def note_error(store, now: float | None = None) -> None:
    """5.57: one more server error (500) for the health checks: kept for a day, at most ERRORS_KEEP."""
    now = now or time.time()
    try:
        store.set("server_errors", json.dumps([t for t in recent_errors(store, now)][-(ERRORS_KEEP - 1):] + [now]))
    except Exception:                                    # noqa: BLE001 (never another error while handling one)
        pass


def recent_errors(store, now: float) -> list[float]:
    try:
        return [t for t in json.loads(store.get("server_errors") or "[]") if now - t < 86400]
    except (ValueError, TypeError):
        return []


def henrik_check(store, now: float) -> tuple:
    """5.53: the key against what HenrikDev answered lately (every request is counted, henrik.USAGE) and the last
    "Test the key": rejected (401/403) since the last good answer is bad; no answer for a day is a warning."""
    from .. import henrik
    last = list(henrik.USAGE)[-200:]
    test = {}
    try:
        test = json.loads(store.get("henrik_test") or "{}")
    except ValueError:
        pass
    seen = [(t, s) for t, s, _k in last] + ([(test["at"], 200 if test.get("ok") else test.get("status") or 0)] if test.get("at") else [])
    seen.sort()
    if seen:
        t, s = seen[-1]
        if s in (401, 403):
            return ("henrik", "bad", "HenrikDev rejects the API key",
                    "Settings › Match data: check the key, or get a new one in the HenrikDev Discord. Matches don't load until then.")
        if s == 200:
            return ("henrik", "ok", f"HenrikDev API key works (last answer {_age(now - t)})")
    return ("henrik", "warn" if not seen else "ok", "HenrikDev API key is set",
            "Not used yet since the start: press Test the key on this page to check it.")


def checks(app, store, now: float | None = None) -> list[dict]:
    """[{key, state: ok|warn|bad, title, detail}] for the health page and /healthz."""
    from .overview import disk
    from .report_tools import ffmpeg
    now = now or time.time()
    ext = app.extensions["nexus"]
    out: list[dict] = []

    def add(key, state, title, detail=""):
        out.append({"key": key, "state": state, "title": title, "detail": detail})

    sr = ext.get("stats")
    last_tick = getattr(sr, "last_tick", 0) if sr else 0
    if ext.get("worker_elsewhere"):                     # 5.10: jobs and background work run in `nexus worker`
        from .worker import seen_ago
        ago = seen_ago(store)
        if ago is None:
            add("ticks", "bad", "The worker isn't running",
                "NEXUS_WORKER=external is set, so coaching jobs and background work wait for `nexus worker`: "
                "start it (sudo systemctl start nexus-worker) and check its log.")
        elif ago > 60:
            add("ticks", "bad", f"The worker last checked in {_age(ago)}",
                "Coaching jobs and background work have stopped: sudo systemctl restart nexus-worker, then check "
                "journalctl -u nexus-worker.")
        else:
            add("ticks", "ok", "The worker is running", "Coaching jobs and background work run in `nexus worker`.")
    elif not last_tick:
        add("ticks", "warn", "Background work hasn't run yet", "It runs every 5 minutes once Nexus is up (syncs, reminders, backups).")
    elif now - last_tick > TICK_OK_S:
        add("ticks", "bad", f"Background work last ran {_age(now - last_tick)}",
            "Syncs, reminders and backups have stopped: restart Nexus and check the server log.")
    else:
        add("ticks", "ok", "Background work is running")
    if store.get("henrik_api_key"):
        add(*henrik_check(store, now))                 # 5.53: does HenrikDev take the key?
    else:
        add("henrik", "bad", "No HenrikDev API key", "Settings › Match data: without it no matches load.")
    d = disk(store.data_dir)
    fp = d.get("free_pct")
    try:
        free = shutil.disk_usage(store.data_dir).free
    except OSError:
        free = None
    gb = 1024 ** 3
    if free is not None and (free < 5 * gb or (fp is not None and fp < 0.03)):
        add("disk", "bad", f"Disk almost full: {d['free']} free", "Overview › Storage: delete old videos and clips.")
    elif free is not None and (free < 20 * gb or (fp is not None and fp < 0.1)):
        add("disk", "warn", f"Disk getting full: {d['free']} free", "Overview › Storage: delete old videos and clips.")
    else:
        add("disk", "ok", f"Disk: {d['free']} free")
    last = bk.last(store)
    if store.get("backup_on") != "1":
        add("backup", "warn", "Nightly backups are off", "Settings › Backups: switch them on and point them at your NAS.")
    elif not last.get("at"):
        add("backup", "warn", "No backup yet", "The first one runs tonight from 04:00, or press Back up now.")
    elif not last.get("ok"):
        add("backup", "bad", "The last backup failed", str(last.get("error") or "")[:240])
    elif now - float(last["at"]) > BACKUP_OK_S:
        add("backup", "bad", f"The last backup is from {_age(now - float(last['at']))}", "Backups should run every night.")
    else:
        add("backup", "ok", f"Last backup {_age(now - float(last['at']))}")
    if not (store.get("backup_dir") or "").strip() and store.get("backup_on") == "1":
        add("backup_place", "warn", "Backups are on the same disk as Nexus", "Settings › Backups › Folder: use your NAS so a dead disk can't take them along.")
    v = bk.last_verify(store)
    if not v.get("at"):
        add("restore", "warn", "No restore test yet", "Settings › Backups › Test the newest backup (it runs after every nightly backup).")
    elif not v.get("ok"):
        add("restore", "bad", "The restore test failed", str(v.get("error") or "")[:240])
    elif now - float(v["at"]) > VERIFY_OK_S:
        add("restore", "warn", f"Last restore test {_age(now - float(v['at']))}", "")
    else:
        add("restore", "ok", f"Restore test passed {_age(now - float(v['at']))}",
            f"{v.get('users', '?')} accounts, {v.get('profiles', '?')} players, {v.get('teams', '?')} teams, {v.get('files', '?')} files")
    if sr is not None:
        failed = sum(1 for s in sr.states().values() if s["status"] == "error" and now - s["t"] < 86400)
        if failed:
            add("jobs", "warn", f"{failed} background job{'s' if failed != 1 else ''} failed today", "Overview lists them.")
        else:
            add("jobs", "ok", "No failed background jobs today")
    stuck = [j for j in store.jobs_with_status("running")]
    if len(stuck) > 3:
        add("reports", "warn", f"{len(stuck)} reports are running at once", "If they don't finish, restart Nexus.")
    add("ffmpeg", "ok" if ffmpeg() else "warn", "Video tools (ffmpeg) found" if ffmpeg() else "ffmpeg not found",
        "" if ffmpeg() else "Clips, highlights and VOD cuts need ffmpeg on the server (sudo apt install ffmpeg).")
    try:
        from .push import available
        add("push", "ok" if available() else "warn", "Push notifications ready" if available() else "Push isn't installed",
            "" if available() else "pip install -e . on the server and restart Nexus.")
    except Exception:
        pass
    # 5.57: server errors, failed reports and the off-site copy count as broken too (alerts.py tells the admins)
    errs = recent_errors(store, now)
    hour = sum(1 for t in errs if now - t < 3600)
    if hour >= ERRORS_BAD:
        add("errors", "bad", f"{hour} server errors in the last hour", "The server log has the details (journalctl -u nexus).")
    elif errs:
        add("errors", "warn", f"{len(errs)} server error{'s' if len(errs) != 1 else ''} today", "The server log has the details.")
    else:
        add("errors", "ok", "No server errors today")
    failed = [j for j in store.jobs_with_status("error") if _ts(j.finished_at or j.created_at) > now - 6 * 3600]
    if len(failed) >= REPORTS_BAD:
        add("report_errors", "bad", f"{len(failed)} reports failed in the last 6 hours",
            "Reports › the failed ones say why; often the match data or the model.")
    elif failed:
        add("report_errors", "warn", f"{len(failed)} report{'s' if len(failed) != 1 else ''} failed lately", "")
    from . import backup as _bk
    if store.get("backup_remote"):
        rl = _bk.last_remote(store)
        if rl.get("at") and not rl.get("ok"):
            add("backup_remote", "bad", "The off-site copy of the backup failed", str(rl.get("error") or "")[:240])
        elif rl.get("ok"):
            add("backup_remote", "ok", f"Off-site copy {_age(now - float(rl['at']))}", str(store.get("backup_remote")))
    dbm = store.get("db_maint")                       # 5.84: the monthly database check
    try:
        dbm = json.loads(dbm) if dbm else {}
    except ValueError:
        dbm = {}
    if dbm.get("check") and dbm["check"] != "ok":
        add("database", "bad", "The database check found a problem", str(dbm["check"])[:240] + " · restore the newest backup.")
    elif dbm.get("at"):
        add("database", "ok", f"Database checked {_age(now - float(dbm['at']))}",
            f"Tidied up (VACUUM): {dbm.get('before', 0) // 1024} KB → {dbm.get('after', 0) // 1024} KB." if dbm.get("after") else "")
    llm = (store.get("ollama_url") or "").strip()
    if llm:
        from .overview import model_usage
        m = model_usage(llm, now)
        add("model", "ok" if m.get("reachable") else "bad", "The local model answers" if m.get("reachable") else "The local model isn't reachable",
            "" if m.get("reachable") else f"{llm}: {m.get('error') or 'no answer'}")
    return out


def summary(items: list[dict]) -> str:
    states = {i["state"] for i in items}
    return "bad" if "bad" in states else ("warn" if "warn" in states else "ok")


def _redact_team(row: dict) -> dict:
    """Webhook URLs and bot settings are secrets of the team's Discord, not data: left out of an export."""
    out = dict(row)
    try:
        d = json.loads(out.get("discord") or "{}")
        out["discord"] = {k: ("(left out)" if "url" in k or "token" in k else v) for k, v in d.items()}
    except ValueError:
        out["discord"] = {}
    for k in ("members", "maps", "premier", "sync"):
        try:
            out[k] = json.loads(out.get(k) or "null")
        except (ValueError, TypeError):
            pass
    return out


def _add_tree(z: zipfile.ZipFile, folder: Path, arc: str) -> int:
    from .. import docstore
    n = 0
    for rel, doc in docstore.under(folder):          # 5.12: the documents kept in the database
        z.writestr(f"{arc}/{rel}", json.dumps(doc, indent=1, ensure_ascii=False))
        n += 1
    if not folder.is_dir():
        return 0
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in ("cache", "clips", "tmp", "__pycache__")]
        for f in files:
            p = Path(root) / f
            try:
                if p.suffix.lower() in EXPORT_SKIP_SUFFIX or p.stat().st_size > EXPORT_FILE_MAX:
                    continue
            except OSError:
                continue
            z.write(p, f"{arc}/{p.relative_to(folder).as_posix()}")
            n += 1
    return n


def export_user(store, user, dest: Path) -> dict:
    """Everything this account put into Nexus, as a zip: the account, its players and their files, the teams it
    owns, its reports' data and its notifications. -> counts"""
    profiles = store.profiles(user.id)
    teams = [t for t in store.teams_for_user(user.id) if t.owner_id == user.id]
    counts = {"players": len(profiles), "teams": len(teams), "reports": 0, "files": 0}
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        acc = {"username": user.username, "display_name": user.display_name, "created_at": getattr(user, "created_at", ""),
               "is_admin": bool(user.is_admin), "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        try:
            acc["prefs"] = json.loads(user.prefs or "{}")
        except ValueError:
            pass
        z.writestr("account.json", json.dumps(acc, indent=1, ensure_ascii=False))
        for p in profiles:
            z.writestr(f"players/{p.id}-{p.name}/player.json", json.dumps(asdict(p), indent=1, ensure_ascii=False))
            counts["files"] += _add_tree(z, store.profile_dir(p.id), f"players/{p.id}-{p.name}/files")
            for j in store.jobs(p.id, 10000):
                meta = {k: getattr(j, k, None) for k in ("id", "match_id", "map", "score", "mode", "status", "created_at",
                                                         "finished_at", "started_at_match", "vod_name")}
                z.writestr(f"players/{p.id}-{p.name}/reports/{j.id}/job.json", json.dumps(meta, indent=1, ensure_ascii=False, default=str))
                jp = store.resolve(j.json_path) if j.json_path else None
                if jp:
                    for f in Path(jp).parent.glob("*.json"):
                        if f.stat().st_size <= EXPORT_FILE_MAX:
                            z.write(f, f"players/{p.id}-{p.name}/reports/{j.id}/{f.name}")
                    counts["reports"] += 1
        for t in teams:
            row = {k: getattr(t, k) for k in t.__dataclass_fields__}
            z.writestr(f"teams/{t.id}-{t.name}/team.json", json.dumps(_redact_team(row), indent=1, ensure_ascii=False))
            counts["files"] += _add_tree(z, store.data_dir / "teams" / str(t.id), f"teams/{t.id}-{t.name}/files")
            z.writestr(f"teams/{t.id}-{t.name}/history.json",                 # 5.53: Team › History
                       json.dumps(store.team_log(t.id, limit=10000), indent=1, ensure_ascii=False, default=str))
        z.writestr("notifications.json", json.dumps(store.inbox(user.id, 1000), indent=1, ensure_ascii=False, default=str))
        z.writestr("access-tokens.json", json.dumps(store.api_tokens(user.id), indent=1, ensure_ascii=False, default=str))   # 5.53: names only
        mine = {p.id for p in profiles}                  # 5.53: the range challenges your players made
        chal = {}
        for k, v in store.kv_like("rchal:"):
            try:
                c = json.loads(v)
            except ValueError:
                continue
            if any(s.get("pid") in mine for s in c.get("scores", [])) or c.get("by_pid") in mine:
                chal[k.split(":", 1)[1]] = c
        if chal:
            z.writestr("practice/range-challenges.json", json.dumps(chal, indent=1, ensure_ascii=False))
        from .. import docstore                          # 5.38: your aim routines, keys and sandbox, and what you shared by code
        for rel in (f"aim/user-{user.id}.json", f"aim/keys-{user.id}.json", f"sandbox/user-{user.id}.json"):
            doc = docstore.read(store.data_dir / rel, None)
            if doc is not None:
                z.writestr(f"practice/{rel.split('/')[-1]}", json.dumps(doc, indent=1, ensure_ascii=False))
                counts["files"] += 1
        from ..stats import routinecodes
        shared = {"routines": {c: r for c, r in routinecodes._codes(store.data_dir).items() if r.get("uid") == user.id}}
        from ..stats import myspots
        shared["spots"] = {c: r for c, r in myspots._codes(store.data_dir).items() if r.get("uid") == user.id}
        if shared["routines"] or shared["spots"]:
            z.writestr("practice/shared-codes.json", json.dumps(shared, indent=1, ensure_ascii=False))
        z.writestr("README.txt", "Your data from Nexus.\n\naccount.json: your account (no password).\nplayers/: each player, "
                   "the files Nexus keeps for it (games, stats, practice, notes) and the data of its coaching reports.\n"
                   "practice/: your aim routines, keys and sandbox, the routines and spots you shared by code, and range "
                   "challenges your players made or played.\n"
                   "access-tokens.json: the names and dates of your access tokens (never the tokens).\n"
                   "teams/: the teams you own and their files (plans, strats, notes, availability, playbook). Discord webhook "
                   "addresses and bot settings are left out: they're keys to the team's Discord.\n"
                   "Videos and clips are left out (too big); they're on the server or in your Medal folder.\n")
    return counts


def register(app, store, admin_required) -> None:
    ext = app.extensions["nexus"]

    def can_overview():
        if not g.user.can("overview"):
            abort(403)

    @app.get("/admin/health")
    def admin_health():
        can_overview()
        from .. import __version__
        items = checks(app, store)
        return render_template("admin_health.html", items=items, state=summary(items), version=__version__,
                               verify=bk.last_verify(store), alerts_on=store.get("alerts_on") != "0")

    @app.post("/admin/health/henrik-test")
    def admin_henrik_test():
        """5.53: one request to HenrikDev with the key (their status page for EU): does it take the key?"""
        can_overview()
        from ..henrik import HenrikClient, HenrikError
        key = store.get("henrik_api_key")
        res = {"at": time.time(), "ok": False, "status": 0}
        try:
            c = HenrikClient(key, store.data_dir / "cache", max_retries=0)
            c.timeout = 15
            c._get("/valorant/v1/status/eu")
            res["ok"] = True
            flash("HenrikDev took the key.", "ok")
        except HenrikError as e:
            res["status"] = getattr(e, "status", 0) or 0
            flash(f"HenrikDev: {e}", "error")
        store.set("henrik_test", json.dumps(res))
        return redirect(url_for("admin_health"))

    @app.get("/healthz")
    def healthz():
        """For an uptime monitor (Uptime Kuma, a cron curl): 200 when nothing is broken, 503 when something is.
        No details without logging in."""
        items = checks(app, store)
        bad = summary(items) == "bad"
        return jsonify(ok=not bad), (503 if bad else 200)

    # 5.90: a status page to share (Settings › Server › Status page): only whether each part works, no details
    STATUS_PARTS = [("Website", None), ("Background work", ("ticks",)), ("Match data (HenrikDev)", ("henrik",)),
                    ("Backups", ("backup", "restore")), ("Database", ("database",)), ("Coaching reports", ("report_errors", "reports"))]

    @app.get("/status")
    def status_page():
        if store.get("status_public") != "1" and not (g.get("user") and g.user.is_admin):
            abort(404)
        items = {c["key"]: c["state"] for c in checks(app, store)}
        rank = {"ok": 0, "warn": 1, "bad": 2}
        parts = []
        for name, keys in STATUS_PARTS:
            states = [items[k] for k in (keys or ()) if k in items]
            st = max(states, key=lambda s: rank.get(s, 0)) if states else "ok"
            if keys and not states:
                continue
            parts.append({"name": name, "state": st})
        overall = max((p["state"] for p in parts), key=lambda s: rank.get(s, 0))
        return render_template("status.html", parts=parts, overall=overall, now=time.time(),
                               public=store.get("status_public") == "1")

    @app.post("/settings/backup-verify")
    @admin_required
    def backup_verify():
        res = bk.verify_newest(store)
        if res.get("ok"):
            flash(f"Restore test passed: {res['file']} reads back whole, the database is fine "
                  f"({res.get('users')} accounts, {res.get('profiles')} players, {res.get('teams')} teams, {res.get('files')} files).", "ok")
        else:
            flash(f"Restore test failed: {res.get('error')}", "error")
        return redirect(url_for("settings", page="server") + "#backup")

    @app.get("/admin/backups/<name>")
    @admin_required
    def backup_download(name: str):
        """Export everything (admins): a backup archive, only by a name from the list."""
        names = {b["name"] for b in bk.list_backups(store)}
        if name not in names:
            abort(404)
        return send_file(bk.backup_dir(store) / name, as_attachment=True, download_name=name, mimetype="application/gzip")

    @app.post("/admin/backups/new")
    @admin_required
    def backup_new_download():
        res = bk.run(store, verify_after=True)
        if not res.get("ok"):
            flash(f"Backup failed: {res.get('error')}", "error")
            return redirect(url_for("settings", page="server") + "#backup")
        return redirect(url_for("backup_download", name=res["file"]))

    @app.get("/account/export")
    def account_export():
        tmpdir = store.data_dir / "tmp"
        tmpdir.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=f"export-{g.user.id}-", suffix=".zip", dir=tmpdir)
        os.close(fd)
        path = Path(name)
        try:
            export_user(store, g.user, path)
        except Exception:
            path.unlink(missing_ok=True)
            app.logger.exception("export for user %s", g.user.id)
            flash("The export failed (details in the server log).", "error")
            return redirect(url_for("account"))
        fh = open(path, "rb")                       # the open file is sent; its name is gone already
        path.unlink(missing_ok=True)
        return send_file(fh, as_attachment=True, mimetype="application/zip",
                         download_name=f"nexus-{g.user.username}-{datetime.now().strftime('%Y-%m-%d')}.zip")

    ext["health_checks"] = lambda: checks(app, store)

    def db_tick(now: float | None = None, force: bool = False) -> dict | None:
        """5.84: once a month, at night (03:00–05:00): PRAGMA integrity_check, then VACUUM if it's fine. VACUUM rewrites
        the database file without the space left by deleted rows; the data stays the same."""
        import os
        import sqlite3
        from datetime import datetime as _dt
        now = now or time.time()
        try:
            last = json.loads(store.get("db_maint") or "{}")
        except ValueError:
            last = {}
        hour = _dt.fromtimestamp(now).hour
        if not force and (now - float(last.get("at") or 0) < 28 * 86400 or not 3 <= hour < 5):
            return None
        out = {"at": now}
        try:
            before = os.path.getsize(store.db_path)
            con = sqlite3.connect(store.db_path, timeout=60, isolation_level=None)
            try:
                out["check"] = str(con.execute("PRAGMA integrity_check").fetchone()[0])
                if out["check"] == "ok":
                    con.execute("VACUUM")
            finally:
                con.close()
            out.update(before=before, after=os.path.getsize(store.db_path))
        except (OSError, sqlite3.Error) as e:
            out["check"] = f"{e.__class__.__name__}: {str(e)[:200]}"
        store.set("db_maint", json.dumps(out))
        if out["check"] != "ok":
            for u in store.users():
                if u.is_admin:
                    store.add_inbox(u.id, "The database check found a problem", out["check"][:500], kind="alert")
        return out
    ext.setdefault("ticks", []).append(db_tick)
    ext["db_tick"] = db_tick
