"""5.57: "take a break?" after 2+ losses tonight (with games loading as soon as a match ends), the off-site copy of
the backup (rclone / scp), push alerts to admins when a health check turns red, and cached team pages."""
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))
from helpers import ADMIN_PW, add_profile, make_user, setup_admin  # noqa: E402

from nexus.stats import sessions as ss  # noqa: E402
from nexus.web import backup as bk  # noqa: E402
from nexus.web import ops  # noqa: E402

NOW = datetime(2026, 12, 7, 22, 0, tzinfo=timezone.utc)


def game(at: datetime, won: float, mid: str) -> dict:
    return {"match_id": mid, "started_at": at.isoformat(), "won": won, "acs": 200.0, "queue": "competitive", "map": "Ascent",
            "agent": "Jett", "length_s": 35 * 60}


def history(n_sessions=12):
    """Earlier sessions: after two losses in a row he won 1 of 4 (often enough for a number)."""
    rows = []
    start = NOW - timedelta(days=n_sessions + 1)
    for s in range(n_sessions):
        t0 = start + timedelta(days=s)
        for i, w in enumerate((1, 0, 0, 0 if s % 4 else 1, 1)):
            rows.append(game(t0 + timedelta(minutes=40 * i), float(w), f"h{s}-{i}"))
    return rows


def tonight(results):
    t0 = NOW - timedelta(minutes=40 * len(results))
    return [game(t0 + timedelta(minutes=40 * i), float(w), f"t{i}") for i, w in enumerate(results)]


def test_break_nudge():
    old = history()
    assert ss.break_nudge(old + tonight([1, 0]), now=NOW) is None                   # one loss: nothing
    assert ss.break_nudge(old + tonight([0, 0, 1]), now=NOW) is None                # ended on a win
    nb = ss.break_nudge(old + tonight([1, 0, 0]), now=NOW)
    assert nb["losses"] == 2 and nb["games"] == 3 and nb["after"] is not None
    assert nb["text"].startswith("2 losses in a row tonight. After 2 losses in a row you win ") and "A short break?" in nb["text"]
    assert ss.break_nudge(old + tonight([1, 0, 0]), now=NOW + timedelta(hours=4)) is None      # that was hours ago
    nb = ss.break_nudge(tonight([0, 0, 0]), now=NOW)                                # not enough history for a number
    assert nb["after"] is None and nb["text"] == "3 losses in a row tonight (3 games). A short break before the next one?"
    assert ss.break_nudge([], now=NOW) is None


def test_break_push_once(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    sr = app.extensions["nexus"]["stats"]
    pid = add_profile(a)
    me = store.user_by_name("manuel")
    rows = history() + tonight([1, 0, 0])
    monkeypatch.setattr(sr, "games", lambda p: SimpleNamespace(rows=lambda: rows))
    assert sr.break_check(pid, now=NOW) == [me.id]
    box = store.inbox(me.id)
    assert box[0]["title"] == "Take a break?" and box[0]["url"] == f"/profiles/{pid}/progress#when" and box[0]["kind"] == "break"
    assert sr.break_check(pid, now=NOW) == []                                       # once for 2 losses
    rows.append(game(NOW + timedelta(minutes=5), 0.0, "t9"))
    assert sr.break_check(pid, now=NOW + timedelta(minutes=10)) == [me.id]          # again at 3
    # switched off in Account › Notifications
    store.set(f"breaknudge:{pid}:{me.id}:{datetime.now().date().isoformat()}", "0")
    store.update_user(me.id, prefs=json.dumps({"notify": {"break": False}}))
    n = len(store.inbox(me.id))
    sr.break_check(pid, now=NOW + timedelta(minutes=10))
    assert len(store.inbox(me.id)) == n
    assert "Take a break?" in a.get("/account").data.decode()


def test_match_end_loads_games(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    sr = app.extensions["nexus"]["stats"]
    pid = add_profile(a)
    other = add_profile(make_user(app, a, "mate"), name="matey", tag="#1")
    queued = []
    monkeypatch.setattr(sr, "submit_import", lambda p: queued.append(p))
    monkeypatch.setattr(sr, "busy", lambda key: False)
    anon = app.test_client()
    tok = anon.post("/api/companion/login", json={"username": "manuel", "password": ADMIN_PW, "device": "PC"}).get_json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    t = time.time()
    r = anon.post("/api/companion/playing", json={"running": True, "match_at": t - 2000, "pid": pid}, headers=h)
    assert r.get_json()["import_queued"] is False and queued == []                 # the first match: nothing ended yet
    r = anon.post("/api/companion/playing", json={"running": True, "match_at": t - 100, "pid": pid}, headers=h)
    assert r.get_json()["import_queued"] is True and queued == [pid]                # a new match: the last one ended
    r = anon.post("/api/companion/playing", json={"running": False, "pid": pid}, headers=h)
    assert r.get_json()["import_queued"] is False and queued == [pid]               # 10 minutes between imports
    store.set(f"autoimport:{pid}", "0")
    anon.post("/api/companion/playing", json={"running": True, "match_at": t - 50, "pid": other}, headers=h)
    r = anon.post("/api/companion/playing", json={"running": False, "pid": other}, headers=h)
    assert r.get_json()["import_queued"] is False and queued == [pid]               # not his profile
    anon.post("/api/companion/playing", json={"running": True, "match_at": t - 40, "pid": pid}, headers=h)
    assert anon.post("/api/companion/playing", json={"running": False, "pid": pid}, headers=h).get_json()["import_queued"]
    assert queued == [pid, pid]


def test_remote_targets_and_copy(app, tmp_path):
    assert bk.remote_kind("nas:backups/nexus") == "rclone" and bk.remote_kind("b2:my-bucket") == "rclone"
    assert bk.remote_kind("manuel@nas.local:/volume1/backup") == "scp"
    for bad in ("", "nothing", "-oProxyCommand=x:y", "nas:../etc", "me@host:relative", "a;b:c", "me@host:/x;rm", "x" * 50 + ":y"):
        assert bk.remote_kind(bad) is None, bad
    arc = tmp_path / "nexus-backup.tar.gz"
    arc.write_bytes(b"x")
    assert bk.remote_command("me@nas:/b", arc) == ["scp", "-B", "-q", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "--",
                                                     str(arc), "me@nas:/b/"]
    assert bk.remote_command("nas:b", arc) == ["rclone", "copy", "--", str(arc), "nas:b"]
    assert bk.remote_command("bad", arc) is None
    store = app.extensions["nexus"]["store"]
    assert bk.copy_remote(store, arc)["error"].startswith("No off-site target")
    store.set("backup_remote", "nas:b")
    calls = []
    ok = bk.copy_remote(store, arc, runner=lambda c: calls.append(c) or SimpleNamespace(returncode=0, stdout="", stderr=""))
    assert ok["ok"] and calls[0][0] == "rclone" and bk.last_remote(store)["ok"]
    fail = bk.copy_remote(store, arc, runner=lambda c: SimpleNamespace(returncode=1, stdout="", stderr="couldn't connect"))
    assert not fail["ok"] and fail["error"] == "couldn't connect" and bk.last_remote(store)["error"] == "couldn't connect"
    c = {x["key"]: x for x in ops.checks(app, store, time.time())}
    assert c["backup_remote"]["state"] == "bad" and "couldn't connect" in c["backup_remote"]["detail"]
    bk.copy_remote(store, arc, runner=lambda c: SimpleNamespace(returncode=0, stdout="", stderr=""))
    assert {x["key"]: x for x in ops.checks(app, store, time.time())}["backup_remote"]["state"] == "ok"


def test_remote_in_settings_and_after_backup(app, monkeypatch):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    base = {"backup_keep": "14", "backup_on": "1", "minimap_roi": store.get("minimap_roi"), "killfeed_roi": store.get("killfeed_roi")}
    assert c.post("/settings", data={**base, "backup_remote": "nope; rm"}).status_code == 302
    assert not store.get("backup_remote")
    assert "Off-site copy: an rclone remote" in c.get("/settings").data.decode()
    c.post("/settings", data={**base, "backup_remote": "nas:nexus"})
    assert store.get("backup_remote") == "nas:nexus"
    page = c.get("/settings?page=server").data.decode()
    assert 'name="backup_remote"' in page and 'value="nas:nexus"' in page
    seen = []
    monkeypatch.setattr(bk, "copy_remote", lambda st, arc, runner=None: seen.append(arc.name) or {"ok": True})
    res = bk.run(store)
    assert res["ok"] and seen == [res["file"]]
    c.post("/settings", data={**base, "backup_remote": ""})
    assert store.get("backup_remote") == ""
    seen.clear()
    bk.run(store)
    assert seen == []


def test_errors_and_admin_alerts(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    make_user(app, a, "mate")
    me, mate = store.user_by_name("manuel"), store.user_by_name("mate")
    now = time.time()
    assert {x["key"]: x for x in ops.checks(app, store, now)}["errors"]["state"] == "ok"
    for i in range(ops.ERRORS_KEEP + 20):
        ops.note_error(store, now - 100000 + i)
    assert len(json.loads(store.get("server_errors"))) == ops.ERRORS_KEEP
    assert {x["key"]: x for x in ops.checks(app, store, now)}["errors"]["state"] == "ok"            # more than a day ago
    ops.note_error(store, now - 7200)
    assert {x["key"]: x for x in ops.checks(app, store, now)}["errors"]["state"] == "warn"
    for i in range(ops.ERRORS_BAD):
        ops.note_error(store, now - i)
    chk = {x["key"]: x for x in ops.checks(app, store, now)}["errors"]
    assert chk["state"] == "bad" and chk["title"] == f"{ops.ERRORS_BAD} server errors in the last hour"
    # the admins hear about it through the alerts (5.13: red twice in a row), as "Server problems" (switchable)
    from nexus.web import alerts
    assert alerts.tick(app, store) == []                                                 # once isn't enough
    assert ("errors", "broken") in alerts.tick(app, store)
    mine = [n for n in store.inbox(me.id) if n["kind"] == "admin"]
    assert mine and mine[0]["title"].startswith("Nexus: ") and mine[0]["url"] == "/admin/health"
    assert not [n for n in store.inbox(mate.id) if n["kind"] == "admin"]               # not an admin
    store.set("server_errors", "[]")
    assert ("errors", "fixed") in alerts.tick(app, store)
    store.update_user(me.id, prefs=json.dumps({"notify": {"admin": False}}))           # switched off: no bell, no push
    n_box = len(store.inbox(me.id))
    for i in range(ops.ERRORS_BAD):
        ops.note_error(store, time.time() - i)
    alerts.tick(app, store)
    assert ("errors", "broken") in alerts.tick(app, store) and len(store.inbox(me.id)) == n_box
    # a 500 counts
    n = len(ops.recent_errors(store, time.time()))
    app.config["PROPAGATE_EXCEPTIONS"] = False

    def boom(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setitem(app.view_functions, "account", boom)
    assert a.get("/account").status_code == 500
    monkeypatch.undo()
    assert len(ops.recent_errors(store, time.time())) == n + 1
    # the "Server problems" switch only for admins
    assert "Server problems" in a.get("/account").data.decode()
    from helpers import login
    assert "Server problems" not in login(app, "mate", "user-pass-123").get("/account").data.decode()


def test_team_pages_cached(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pid = add_profile(a)
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])
    cached = app.extensions["nexus"]["team_cached"]
    calls = []

    def fn():
        calls.append(1)
        return len(calls)
    t = store.team(tid)
    assert cached("x", t, None, fn) == 1 and cached("x", t, None, fn) == 1 and cached("x", t, [1], fn) == 2
    sr = app.extensions["nexus"]["stats"]
    gs = sr.games(pid)
    gs.save({"version": 1, "games": {"m1": {"match_id": "m1", "started_at": "2026-12-01T19:00:00+00:00"}}})
    assert cached("x", t, [1], fn) == 3                                                  # his games changed
    store.update_team(tid, members=[{"pid": pid, "kind": "sub"}])
    assert cached("x", store.team(tid), [1], fn) == 4                                    # the roster changed
    for path in ("roles", "roles/days", "records"):
        assert a.get(f"/teams/{tid}/{path}").status_code == 200
        assert a.get(f"/teams/{tid}/{path}").status_code == 200


def test_old_database_gets_tokens_and_team_log(tmp_path):
    """A database from before 5.48 (migrations 1–4 done, no api_tokens or team_log): migration 5 adds both, and the
    Account page's tokens and the team history work."""
    import sqlite3

    from nexus.web import migrations
    from nexus.web.store import Store
    s = Store(tmp_path)
    uid = s.create_user("old", "pw-123456789", is_admin=True)
    db = s.db_path
    c = sqlite3.connect(db, isolation_level=None)
    c.execute("DROP TABLE api_tokens")
    c.execute("DROP TABLE team_log")
    c.execute("UPDATE schema_version SET version = 4")
    c.close()
    s2 = Store(tmp_path)
    assert 5 in s2.migrated and migrations.version(sqlite3.connect(db)) == migrations.latest()
    c = sqlite3.connect(db)
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"api_tokens", "team_log"} <= tables
    assert "scope" in [r[1] for r in c.execute("PRAGMA table_info(api_tokens)")]
    assert "url" in [r[1] for r in c.execute("PRAGMA table_info(team_log)")]
    assert s2.api_tokens(uid) == []
