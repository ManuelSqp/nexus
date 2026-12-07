"""5.72: check my lineup, the sub pool, the mood trend, team export/import, demo mode."""
import io
import json
import time

from helpers import add_profile, setup_admin

from nexus.stats import checkins as ck
from nexus.stats import teamexport as tx


def _team(app, a):
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    return store, me, store.create_team(me.id, "Peek")


def test_lineup_check(app):
    a = setup_admin(app)
    store, me, tid = _team(app, a)
    uid = store.create_user("mate", "pw-mate-1234567", is_admin=False)
    store.add_team_access(tid, uid)
    lid = store.add_lineup(tid, me.id, map="Bind", agent="Sova", title="Dart B", url="")
    page = a.get(f"/teams/{tid}/lineups?map=Bind").data.decode()
    assert "Check my lineup" in page
    a.post(f"/teams/{tid}/lineups/{lid}/check", data={"act": "ask", "to": str(uid)})
    c = store.team(tid).sync_info["lineup_checks"][0]
    assert c["to"] == uid and c["status"] == "asked" and c["to_name"] == "mate"
    assert a.post(f"/teams/{tid}/lineups/{lid}/check", data={"act": "ask", "to": str(me.id)}).status_code == 400
    m = app.test_client()
    m.post("/login", data={"username": "mate", "password": "pw-mate-1234567"})
    page = m.get(f"/teams/{tid}/lineups?map=Bind").data.decode()
    assert 'id="checks"' in page and "Dart B" in page
    m.post(f"/teams/{tid}/lineups/{lid}/check", data={"act": "broken", "id": c["id"], "note": "lands short"})
    c = store.team(tid).sync_info["lineup_checks"][0]
    assert c["status"] == "broken" and c["note"] == "lands short"
    assert "lands short" in a.get(f"/teams/{tid}/lineups?map=Bind").data.decode()
    assert a.post(f"/teams/{tid}/lineups/{lid}/check", data={"act": "works", "id": c["id"]}).status_code == 404   # not his


def test_sub_pool(app):
    a = setup_admin(app)
    store, me, tid = _team(app, a)
    pa = add_profile(a, "adv1ce", "#LFT")
    assert "Nobody is in the pool yet." in a.get("/subs").data.decode()
    a.post("/subs", data={"act": "join", "pid": str(pa), "days": ["Mon", "Fri", "Nope"], "note": "Diamond, any role"})
    d = json.loads((store.data_dir / "subpool.json").read_text())
    assert d[str(me.id)]["days"] == ["Mon", "Fri"]
    page = a.get("/subs").data.decode()
    assert "adv1ce#LFT" in page and "Diamond, any role" in page
    assert a.post("/subs", data={"act": "ask", "uid": str(me.id), "tid": str(tid)}).status_code == 400   # not yourself
    a.post("/subs", data={"act": "leave"})
    assert str(me.id) not in json.loads((store.data_dir / "subpool.json").read_text())


def test_mood():
    now = time.time()
    data = {}
    for wk, mood in ((3, 5), (2, 4), (1, 3)):
        data[f"m{wk}"] = {str(p): {"mood": mood, "comms": 4, "at": now - wk * 7 * 86400} for p in (1, 2)}
    ws = ck.weekly(data, now=now)
    assert [w["mood"] for w in ws] == [5.0, 4.0, 3.0] and ck.mood_dropping(ws)
    data["m1"] = {str(p): {"mood": 5, "at": now - 7 * 86400} for p in (1, 2)}
    assert not ck.mood_dropping(ck.weekly(data, now=now))


def test_mood_tick(app):
    a = setup_admin(app)
    store, me, tid = _team(app, a)
    sr = app.extensions["nexus"]["stats"]
    now = time.time()
    ck.save(sr.team_dir(tid), {f"m{wk}": {str(p): {"mood": mood, "at": now - wk * 7 * 86400} for p in (1, 2)}
                               for wk, mood in ((3, 5), (2, 4), (1, 3))})
    tick = app.extensions["nexus"]["mood_tick"]
    assert tid in tick(now) and tid not in tick(now)          # once a week
    assert "Mood and comms by week" in a.get(f"/teams/{tid}/checkin").data.decode()


def test_export_import(app):
    a = setup_admin(app)
    store, me, tid = _team(app, a)
    pa = add_profile(a, "adv1ce", "#LFT")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "roles": ["Entry"], "discord_id": "123"}], maps=["Bind"],
                      sync={"events": [{"id": "e1", "date": "2030-01-01"}], "gcal": {"refresh": "SECRET"}})
    store.create_strat(tid, me.id, "Bind", "attack", "B rush", {"steps": [{"name": "Go", "items": []}]})
    store.add_lineup(tid, me.id, map="Bind", agent="Viper", title="Wall")
    sr = app.extensions["nexus"]["stats"]
    ck.save(sr.team_dir(tid), {"m1": {str(pa): {"mood": 4}}})
    r = a.get(f"/teams/{tid}/export")
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"]
    d = json.loads(r.data)
    assert tx.check(d) is None and "SECRET" not in r.data.decode() and "123" not in json.dumps(d["members"])
    assert d["members"][0]["riot_id"] == "adv1ce#LFT" and d["files"]["checkins.json"] == {"m1": {"adv1ce#LFT": {"mood": 4}}}
    d["team"]["name"] = "Peek moved"
    d["members"].append({"riot_id": "New#EU9", "kind": "sub"})
    r = a.post("/teams/import", data={"file": (io.BytesIO(json.dumps(d).encode()), "t.json")}, content_type="multipart/form-data")
    assert r.status_code == 302
    nt = next(t for t in store.teams_for_user(me.id) if t.name == "Peek moved")
    assert [m["kind"] for m in nt.member_list] == ["starter", "sub"] and nt.member_list[0]["pid"] == pa
    assert store.profile(nt.member_list[1]["pid"]).tag == "EU9"
    assert [s["name"] for s in store.strats(nt.id)] == ["B rush"] and store.lineups(nt.id)[0]["title"] == "Wall"
    assert ck.load(sr.team_dir(nt.id)) == {"m1": {str(pa): {"mood": 4}}}
    assert "gcal" not in nt.sync_info
    r = a.post("/teams/import", data={"file": (io.BytesIO(b'{"x": 1}'), "t.json")}, content_type="multipart/form-data")
    assert r.status_code == 302 and not any(t.name == "x" for t in store.teams_for_user(me.id))


def test_demo(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    assert "Make the demo team" in a.get("/settings/demo").data.decode()
    r = a.post("/settings/demo", data={"act": "create"})
    assert r.status_code == 302
    cur = json.loads(store.get("demo"))
    t = store.team(cur["tid"])
    assert t.name == "Demo team" and len(t.member_list) == 5 and len(store.strats(t.id)) == 3
    sr = app.extensions["nexus"]["stats"]
    assert len(sr.games(cur["pids"][0]).rows()) > 10
    assert a.get(f"/teams/{t.id}/roles").status_code == 200 and a.get(f"/profiles/{cur['pids'][0]}/stats").status_code == 200
    a.post("/settings/demo", data={"act": "remove"})
    assert store.team(cur["tid"]) is None and store.profile(cur["pids"][0]) is None and not store.get("demo")
