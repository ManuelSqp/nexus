"""5.84: offline practice, feedback, the database check, server setup steps."""
import time

from helpers import add_profile, setup_admin


def test_offline_run_keeps_its_day(app):
    from nexus.stats import trainer as tr
    c = setup_admin(app)
    pid = add_profile(c, "adv1ce", "#LFT")
    sc = next(k for k, v in tr.SCENARIOS.items() if v["kind"] == "click")
    at = (time.time() - 2 * 86400) * 1000
    r = c.post(f"/profiles/{pid}/trainer/runs", json={"scenario": sc, "score": 50, "seconds": 30, "hits": 5, "shots": 6, "offline_at": at})
    assert r.status_code == 200, r.get_data(as_text=True)
    from nexus.web.aim import _read
    f = app.extensions["nexus"]["stats"].games(pid).path.parent / "trainer.json"
    d = _read(f, {})
    assert abs(d["runs"][-1]["t"] - at / 1000) < 1
    r = c.post(f"/profiles/{pid}/trainer/runs", json={"scenario": sc, "score": 50, "seconds": 30, "hits": 5, "shots": 6, "offline_at": 1e15})   # future: ignored
    d = _read(f, {})
    assert abs(d["runs"][-1]["t"] - time.time()) < 60


def test_feedback_goes_to_admins(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    r = c.post("/feedback", data={"text": "The map is broken", "page": "//evil.com"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/") and "evil" not in r.headers["Location"]
    assert any("The map is broken" in (x.get("body") or "") for x in store.inbox(me.id))


def test_db_tick(app):
    setup_admin(app)
    tick = app.extensions["nexus"]["db_tick"]
    assert tick(time.mktime((2026, 12, 8, 12, 0, 0, 0, 0, -1))) is None          # midday: not now
    out = tick(force=True)
    assert out["check"] == "ok" and out["after"] > 0
    assert tick(time.time() + 3600) is None                                      # once a month
    keys = {x["key"]: x for x in app.extensions["nexus"]["health_checks"]()}
    assert keys["database"]["state"] == "ok"


def test_server_steps():
    from nexus.stats import onboarding as ob
    ss = ob.steps({"player": True, "key": True, "backup": False, "discord": None, "team": False}, {})
    assert [s["id"] for s in ss] == ["player", "key", "backup", "team"]


def test_feedback_box_markup(app):
    """The feedback box: its own icon, a box that floats in the top bar (CSS), closed by ui.js on outside clicks."""
    c = setup_admin(app)
    page = c.get("/changelog").data.decode()
    assert "data-fb" in page and 'class="fb-pop"' in page and "fb-title" in page
    css = (app.static_folder and open(app.static_folder + "/app.css", encoding="utf-8").read()) or ""
    assert ".nav-top .fb-box>.fb-pop{position:absolute" in css
