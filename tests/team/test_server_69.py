"""5.69: strat diffs, the HenrikDev wait estimate, the spectator role, one-click update, Google Calendar sync,
the 3D accessibility options and match-day pages offline."""
import datetime as dt
import json
from pathlib import Path

from helpers import setup_admin

from nexus.stats import gcal as gc
from nexus.stats import stratdiff
from nexus.web.overview import wait_estimate

ROOT = Path(__file__).parents[2]


def test_stratdiff():
    a = {"steps": [{"name": "Setup", "call": "slow", "items": [{"id": "1", "t": "agent", "a": "Sova", "c": "us", "x": 0.1, "y": 0.1},
                                                              {"id": "2", "t": "smoke", "x": 0.5, "y": 0.5}]}],
         "jobs": {"Sova": "dart A main"}, "notes": "x"}
    b = {"steps": [{"name": "Setup", "call": "fast", "items": [{"id": "1", "t": "agent", "a": "Sova", "c": "us", "x": 0.3, "y": 0.1},
                                                              {"id": "3", "t": "molly"}]},
                   {"name": "Hit", "items": []}], "jobs": {"Sova": "dart B"}, "notes": "x"}
    out = stratdiff.diff(a, b)
    assert "~ Setup: call “slow” → “fast”" in out and "~ Setup: agent Sova moved" in out
    assert "+ Setup: molly" in out and "− Setup: smoke" in out and "+ step 2 “Hit” added (0 things)" in out
    assert "~ job Sova: “dart A main” → “dart B”" in out and "~ notes changed" not in out
    assert stratdiff.diff(a, a) == [] and stratdiff.diff(b, {"steps": []})[0].startswith("− step 1")


def test_wait_estimate():
    assert wait_estimate({}, 10) is None
    assert wait_estimate({"limit": "30", "remaining": "30", "reset": "40"}, 25) == 0
    assert wait_estimate({"limit": "30", "remaining": "10", "reset": "40"}, 25) == 40
    assert wait_estimate({"limit": "30", "remaining": "0", "reset": "20"}, 100) == 200
    assert wait_estimate({"limit": "30", "remaining": "0", "reset": "20"}, 10, age_s=30) == 0     # the window is over


def test_gcal_pure():
    now = dt.datetime(2026, 12, 7, 12, 0)
    e = lambda uid, h=19, title="match": {"uid": uid, "start": dt.datetime(2026, 12, 8, h), "end": dt.datetime(2026, 12, 8, h + 1),   # noqa: E731
                                          "title": title, "text": ""}
    known = {"a": {"gid": "G1", "h": gc.digest(e("a")), "end": "2026-12-08T20:00:00"},
             "b": {"gid": "G2", "h": "old", "end": "2026-12-08T20:00:00"},
             "gone": {"gid": "G3", "h": "x", "end": "2026-12-09T20:00:00"},
             "past": {"gid": "G4", "h": "x", "end": "2026-12-01T20:00:00"}}
    p = gc.plan([e("a"), e("b", 18), e("c")], known, now)
    assert [x["uid"] for x in p["create"]] == ["c"] and [g for g, _ in p["update"]] == ["G2"] and p["delete"] == [("gone", "G3")]
    b = gc.body(e("c"), "t1")
    assert b["summary"] == "match" and b["extendedProperties"]["private"]["nexus"] == "t1:c" and "T19:00:00" in b["start"]["dateTime"]
    items = [{"id": "x1", "summary": "Scrim vs Foo", "start": {"dateTime": "2026-12-09T19:30:00+01:00"}, "end": {"dateTime": "2026-12-09T21:00:00+01:00"}},
             {"id": "x2", "summary": "all day", "start": {"date": "2026-12-09"}},
             {"id": "x3", "summary": "ours", "start": {"dateTime": "2026-12-09T19:30:00Z"}, "extendedProperties": {"private": {"nexus": "t1:c"}}},
             {"id": "x4", "status": "cancelled", "start": {"dateTime": "2026-12-09T19:30:00Z"}}]
    got = gc.incoming(items)
    assert len(got) == 1 and got[0]["title"] == "Scrim vs Foo" and got[0]["minutes"] == 90 and got[0]["id"].startswith("g")
    evs = [{"id": "ab12", "date": "2026-12-09"}, {"id": "gold", "src": "google", "date": "2026-12-10"},
           {"id": "gpast", "src": "google", "date": "2026-12-01"}]
    assert [x["id"] for x in gc.merge(evs, got, "2026-12-07")] == ["ab12", "gpast", got[0]["id"]]


def test_gcal_sync(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    page = a.get(f"/teams/{tid}/settings").data.decode()
    assert 'id="gcal"' in page and "Connect Google Calendar" in page
    r = a.post(f"/teams/{tid}/gcal", data={"act": "connect"})
    assert r.status_code == 302 and "#gcal" in r.headers["Location"]                  # no client yet
    a.post("/settings/google", data={"client_id": "cid.apps", "client_secret": "sec"})
    assert a.get("/gcal/callback?state=wrong&code=x").status_code == 400
    r = a.post(f"/teams/{tid}/gcal", data={"act": "connect"})
    assert r.headers["Location"].startswith("https://accounts.google.com/") and "cid.apps" in r.headers["Location"]
    import nexus.web.gcal as wg
    calls = []

    class R:
        def __init__(self, code, data):
            self.status_code, self._d = code, data
            self.content = b"x" if data is not None else b""

        def json(self):
            return self._d
    monkeypatch.setattr(wg.requests, "post", lambda url, data=None, timeout=None: R(200, {"access_token": "AT", "refresh_token": "RT"}))

    def req(method, url, headers=None, timeout=None, json=None, params=None):
        calls.append((method, url, json))
        if url.endswith("/calendarList"):
            return R(200, {"items": [{"id": "team@group", "summary": "Peek", "accessRole": "owner", "primary": False},
                                     {"id": "me@x", "summary": "Me", "accessRole": "owner", "primary": True}]})
        if method == "POST":
            return R(200, {"id": "GID-" + str(len(calls))})
        if method == "GET":
            return R(200, {"items": [{"id": "x1", "summary": "Scrim", "start": {"dateTime": "2030-01-02T19:30:00+01:00"},
                                      "end": {"dateTime": "2030-01-02T21:00:00+01:00"}}]})
        return R(204, None)
    monkeypatch.setattr(wg.requests, "request", req)
    with a.session_transaction() as s:
        state = s["gcal_state"]["s"]
    r = a.get(f"/gcal/callback?state={state}&code=abc")
    gi = store.team(tid).sync_info["gcal"]
    assert gi["refresh"] == "RT" and gi["calendar"] == "me@x" and len(gi["calendars"]) == 2
    a.post(f"/teams/{tid}/gcal", data={"act": "calendar", "calendar": "team@group"})
    assert store.team(tid).sync_info["gcal"]["calendar"] == "team@group"
    store.update_team(tid, sync={**store.team(tid).sync_info, "events": [{"id": "ab12", "date": "2030-01-05", "time": "19:00",
                                                                           "kind": "scrim", "title": "vs Foo", "map": "", "minutes": 90}]})
    ext = app.extensions["nexus"]
    monkeypatch.setattr("nexus.web.practice.date", type("D", (), {"today": staticmethod(lambda: dt.date(2030, 1, 1))}), raising=False)
    msg = ext["gcal_sync"](store.team(tid), dt.datetime(2030, 1, 1, 12, 0))
    assert msg.startswith("Synced"), msg
    info = store.team(tid).sync_info
    assert any(e.get("src") == "google" and e["title"] == "Scrim" for e in info["events"])
    assert any(m == "GET" and "team%40group" in u for m, u, _ in calls)
    a.post(f"/teams/{tid}/gcal", data={"act": "disconnect"})
    info = store.team(tid).sync_info
    assert "gcal" not in info and not any(e.get("src") == "google" for e in info["events"])


def test_spectator(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    uid = store.create_user("coach", "pw-coach-123456", is_admin=False)
    store.add_team_access(tid, uid)
    a.post(f"/teams/{tid}/access", data={"uid": str(uid), "role": "spectator"})
    assert store.team_role(tid, uid) == "spectator"
    c = app.test_client()
    r = c.post("/login", data={"username": "coach", "password": "pw-coach-123456"})
    assert r.status_code in (302, 303)
    page = c.get(f"/teams/{tid}/goals").data.decode()
    assert "watching this team as a spectator" in page
    assert c.post(f"/teams/{tid}/goals", data={"text": "x"}).status_code == 403
    assert c.post(f"/teams/{tid}/notes", data={"text": "x"}).status_code == 403
    assert c.post(f"/api/teams/{tid}/practice", json={"action": "add"}).status_code == 403


def test_update_page(app, monkeypatch):
    """Update now on the web only asks: it leaves data/.update-requested for nexus-self-update.path, which runs the
    update outside the web app's sandbox (read-only code, no sudo). Without the watcher it says what to install."""
    a = setup_admin(app)
    import nexus.self_update as core
    import nexus.web.selfupdate as su
    store = app.extensions["nexus"]["store"]
    units = {core.TIMER: {"active": True, "next": "Mon 2026-12-21 04:12:00 CET", "last": ""}, core.WATCH: {}}
    monkeypatch.setattr(core, "unit", lambda name: units.get(name, {}))
    monkeypatch.setattr(su, "ROOT", ROOT)
    page = a.get("/settings/update").data.decode()
    assert "Update Nexus" in page and "once a week · next <span translate=\"no\">Mon 2026-12-21 04:12:00 CET" in page
    assert "sudo systemctl enable --now nexus-self-update.path" in page and "sudoers" not in page
    if not (ROOT / ".git").exists():
        return
    a.post("/settings/update", data={"act": "update"})                      # no watcher: nothing requested
    assert core.requested(store.data_dir) is None
    units[core.WATCH] = {"active": True, "next": "", "last": ""}
    r = a.post("/settings/update", data={"act": "update", "back": "overview"})
    assert r.headers["Location"].endswith("/admin/overview")
    req = core.requested(store.data_dir)
    assert req and req["by"] == "manuel" and (store.data_dir / core.REQUEST_FILE).is_file()
    assert "Update requested" in a.get("/settings/update").data.decode()
    ov = a.get("/admin/overview").data.decode()
    assert "Update requested…" in ov and "next automatic update" in ov and "data-upd-pending" in ov
    assert req["stale"] is False and "reloads by itself" in a.get("/settings/update").data.decode()
    import json as _json
    (store.data_dir / core.REQUEST_FILE).write_text(_json.dumps({"at": 1, "by": "manuel"}))   # never picked up
    assert core.requested(store.data_dir)["stale"] is True
    page = a.get("/settings/update").data.decode()
    assert "didn't pick up the request" in page and "journalctl -u nexus-self-update" in page and "data-upd-pending" not in page
    assert "wasn't picked up" in a.get("/admin/overview").data.decode()
    # 5.106.1: the service took the request but is still installing: the pages keep waiting
    (store.data_dir / core.REQUEST_FILE).unlink()
    units[core.SERVICE] = {"active": False, "state": "activating"}
    page = a.get("/settings/update").data.decode()
    assert "Updating…" in page and "data-upd-pending" in page and "Updating…" in a.get("/admin/overview").data.decode()
    units[core.SERVICE] = {"active": False, "state": "inactive"}
    assert core.progress(store.data_dir) is None and "data-upd-pending" not in a.get("/settings/update").data.decode()
    assert a.post("/settings/update", data={"act": "rollback"}).status_code == 400


def test_timer_reads_systemctl(monkeypatch):
    import subprocess
    from types import SimpleNamespace

    import nexus.self_update as core
    out = "ActiveState=active\nLoadState=loaded\nNextElapseUSecRealtime=Tue 2026-12-15 09:44:06 CET\nLastTriggerUSec=n/a\n"
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout=out))
    assert core.timer() == {"active": True, "state": "active", "next": "Tue 2026-12-15 09:44:06 CET", "last": ""}
    assert core.unit(core.WATCH)["active"] is True
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="LoadState=not-found\n"))
    assert core.timer() == {}

    def missing(*a, **k):
        raise FileNotFoundError("systemctl")
    monkeypatch.setattr(subprocess, "run", missing)
    assert core.timer() == {}


def test_static_bits(app):
    js = (ROOT / "nexus/web/static/a11y3d.js").read_text()
    assert "nx-3d-a11y" in js and "cvd" in js
    for t in ("strat_3d", "replay_view", "maps3d", "drill_view"):
        assert "a11y3d.js" in (ROOT / f"nexus/web/templates/{t}.html").read_text()
    a = setup_admin(app)
    sw = a.get("/sw.js").data.decode()
    assert "Nexus-matchday" in sw and "strats\\/cards" in sw
    assert json.loads(a.get("/manifest.webmanifest").data)
