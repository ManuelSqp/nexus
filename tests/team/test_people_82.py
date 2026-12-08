"""5.82: player of the match, kudos, feedback tips, away days, the timeline."""
from datetime import date, timedelta

from helpers import add_profile, setup_admin

from nexus.stats import checkins as ck


def test_potm(tmp_path):
    ck.record(tmp_path, "m1", 1, None, 3, 3, "", {1, 2, 3}, "", 2)
    ck.record(tmp_path, "m1", 3, None, 3, 3, "", {1, 2, 3}, "", 2)
    ck.record(tmp_path, "m1", 2, None, 3, 3, "", {1, 2, 3}, "", 2)       # not yourself
    d = ck.load(tmp_path)
    assert d["m1"]["2"]["potm"] is None and ck.potm(d["m1"]) == (2, 2) and ck.potm_table(d) == [(2, 1)]
    ck.record(tmp_path, "m2", 1, None, 3, 3, "", None, "", 3)
    ck.record(tmp_path, "m2", 3, None, 3, 3, "", None, "", 1)
    assert ck.potm(ck.load(tmp_path)["m2"]) is None                       # a tie


def _setup(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Mate", "#EU1")
    uid = store.create_user("mate", "pw-mate-1234567", is_admin=False)
    tid = store.create_team(me.id, "Peek")
    store.add_team_access(tid, uid)
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "user_id": me.id}, {"pid": pb, "kind": "starter", "user_id": uid}])
    m = app.test_client()
    m.post("/login", data={"username": "mate", "password": "pw-mate-1234567"})
    return a, m, store, tid, pa, pb


def test_kudos_feedback(app):
    a, m, store, tid, pa, pb = _setup(app)
    assert a.post(f"/teams/{tid}/kudos", data={"pid": str(pa), "text": "x"}).status_code == 400       # not yourself
    a.post(f"/teams/{tid}/kudos", data={"pid": str(pb), "text": "great clutch on Bind"})
    assert "great clutch on Bind" in a.get(f"/teams/{tid}/month").data.decode()
    assert "great clutch on Bind" in m.get(f"/profiles/{pb}/today").data.decode()
    a.post(f"/teams/{tid}/feedback", data={"pid": str(pb), "tip": "call the utility you used"})
    a.post(f"/teams/{tid}/feedback", data={"pid": str(pb), "tip": "second one"})
    page = m.get(f"/teams/{tid}/feedback").data.decode()
    assert "call the utility you used" in page and "second one" not in page and "manuel" not in page.split("Tips for you")[1].split("</section>")[0]
    assert "call the utility you used" not in a.get(f"/teams/{tid}/feedback").data.decode()


def test_away_timeline(app):
    a, m, store, tid, pa, pb = _setup(app)
    d1 = date.today() + timedelta(days=1)
    m.post(f"/teams/{tid}/away", data={"pid": str(pb), "from": d1.isoformat(), "to": (d1 + timedelta(days=2)).isoformat(), "note": "exams"})
    assert m.post(f"/teams/{tid}/away", data={"pid": str(pa), "from": d1.isoformat(), "to": d1.isoformat()}).status_code == 400
    page = a.get(f"/teams/{tid}/month").data.decode()
    assert "🏖 Mate" in page and "exams" in page
    assert "Team made in Nexus" in a.get(f"/teams/{tid}/timeline").data.decode()
