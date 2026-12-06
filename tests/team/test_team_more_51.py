"""5.51: team history links to what changed, playbook versions, a push when a strat of this week's map changes,
who came to the review evenings, "Review at 21:00?", and the weekly team report's new parts."""
import json
from datetime import datetime
from pathlib import Path

from helpers import add_profile, make_user, setup_admin

from nexus import docstore
from nexus.stats import teamreport as trp

ROOT = Path(__file__).parents[2]


def _team(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    mate = make_user(app, a, "mate")
    uid = store.user_by_name("mate").id
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "user_id": me.id}])
    store.add_team_access(tid, uid)
    return a, mate, store, tid, uid


def test_playbook_versions_and_history_links(app):
    a, mate, store, tid, uid = _team(app)
    a.post(f"/teams/{tid}/playbook", data={"playbook": "economy_rules:\n  - first\n"})
    a.post(f"/teams/{tid}/playbook", data={"playbook": "economy_rules:\n  - second\n"})
    vs = store.playbook_versions(tid)
    assert len(vs) == 1 and vs[0]["by"] == "manuel" and store.playbook_version(tid, vs[0]["id"]).strip().endswith("- first")
    assert store.playbook_version(tid, "../x") is None
    page = a.get(f"/teams/{tid}/playbook").data.decode()
    assert 'id="versions"' in page and "- first" in page
    r = a.post(f"/teams/{tid}/playbook/versions/{vs[0]['id']}/restore")
    assert r.status_code == 302 and "- first" in store.team_playbook(tid)
    assert len(store.playbook_versions(tid)) == 2                       # "second" kept too
    assert mate.post(f"/teams/{tid}/playbook/versions/{vs[0]['id']}/restore").status_code == 403
    top = store.team_log(tid)[0]
    assert top["what"] == "Older version of the playbook restored" and top["url"].endswith(f"/teams/{tid}/playbook#versions")
    hist = a.get(f"/teams/{tid}/history").data.decode()
    assert "Earlier versions" in hist and f"/teams/{tid}/playbook#versions" in hist
    for i in range(store.PLAYBOOK_VERSIONS_KEPT + 3):
        store.set_team_playbook(tid, f"x: {i}\n")
    assert len(store.playbook_versions(tid)) == store.PLAYBOOK_VERSIONS_KEPT


def test_strat_links_and_push(app):
    a, mate, store, tid, uid = _team(app)
    app.extensions["nexus"]["week_map"] = lambda t: "Ascent"
    a.post(f"/teams/{tid}/strats", data={"map": "Ascent", "side": "attack", "name": "A split"})
    sid = store.strats(tid)[0]["id"]
    board = {"steps": [{"items": [{"type": "agent", "x": 0.5, "y": 0.5, "agent": "Jett"}]}]}
    assert a.post(f"/api/teams/{tid}/strats/{sid}", json={"data": board}).status_code == 200
    top = store.team_log(tid)[0]
    assert top["what"] == "Strat edited" and top["url"].endswith(f"/teams/{tid}/strats/{sid}?hist=1")
    inbox = store.inbox(uid)
    assert inbox and inbox[0]["title"] == "manuel: Strat edited" and "A split · Ascent · attack" in inbox[0]["body"]
    a.post(f"/api/teams/{tid}/strats/{sid}", json={"data": board})
    assert len(store.inbox(uid)) == 1                                   # not again within 30 minutes
    # another map: no push
    a.post(f"/teams/{tid}/strats", data={"map": "Bind", "side": "attack", "name": "B rush"})
    sid2 = next(s["id"] for s in store.strats(tid) if s["name"] == "B rush")
    a.post(f"/api/teams/{tid}/strats/{sid2}", json={"data": board})
    assert len(store.inbox(uid)) == 1
    assert "?hist=1" in a.get(f"/teams/{tid}/history").data.decode()
    assert "get('hist') === '1'" in a.get(f"/teams/{tid}/strats/{sid}").data.decode()


def test_attendance(app):
    a, mate, store, tid, uid = _team(app)
    sr_dir = store.data_dir / "teams" / str(tid) / "evenings"
    base = {"map": "Ascent", "score": "13–9", "opponent": "x", "rounds": [], "marks": {}, "current": 1, "host": "manuel",
            "players": [], "finished": False}
    now = datetime.now().timestamp()
    docstore.write(sr_dir / "aaaaaaaaaa.json", {**base, "id": "aaaaaaaaaa", "created": now - 86400 * 3,
                                                "attended": {"1": "manuel"}, "finished": True})
    docstore.write(sr_dir / "bbbbbbbbbb.json", {**base, "id": "bbbbbbbbbb", "created": now - 3600})
    assert mate.get(f"/api/teams/{tid}/review-evening/bbbbbbbbbb").status_code == 200
    assert a.get(f"/api/teams/{tid}/review-evening/bbbbbbbbbb").status_code == 200
    att = app.extensions["nexus"]["attendance"](tid)
    assert [e["map"] for e in att["evenings"]] == ["Ascent", "Ascent"]
    assert [(p["name"], p["marks"], p["n"]) for p in att["people"]] == [("manuel", [True, True], 2), ("mate", [False, True], 1)]
    page = a.get(f"/teams/{tid}/review-evening").data.decode()
    assert 'id="attendance"' in page and "<b>2</b>/2" in page


def test_review_at(app):
    a, mate, store, tid, uid = _team(app)
    assert a.post(f"/api/teams/{tid}/review-at", json={"time": "25:00"}).status_code == 400
    r = a.post(f"/api/teams/{tid}/review-at", json={"time": "21:30"})
    assert r.status_code == 200 and r.get_json()["plan"]["yes"] == ["manuel"]
    assert store.inbox(uid)[0]["title"] == "Review at 21:30?"
    assert mate.post(f"/api/teams/{tid}/review-at/answer", json={"answer": "yes"}).get_json()["plan"]["yes"] == ["manuel", "mate"]
    d = mate.get(f"/api/teams/{tid}/online").get_json()
    assert d["plan"]["time"] == "21:30" and d["plan"]["mine"] == "yes"
    tick = app.extensions["nexus"]["review_at_tick"]
    day = datetime.now().date()
    assert tick(datetime.combine(day, datetime.min.time()).replace(hour=20)) == []
    assert tick(datetime.combine(day, datetime.min.time()).replace(hour=21, minute=22)) == [tid]
    assert tick(datetime.combine(day, datetime.min.time()).replace(hour=21, minute=25)) == []           # once
    assert store.inbox(uid)[0]["title"] == "Review at 21:30" and "8 minutes" in store.inbox(uid)[0]["body"]
    s = make_user(app, a, "stranger")
    assert s.post(f"/api/teams/{tid}/review-at/answer", json={"answer": "yes"}).status_code == 404


def test_weekly_report_parts():
    rows = [{"kind": "strats", "what": "Strat edited", "who": "adv1ce", "n": 3, "detail": "A"},
            {"kind": "strats", "what": "New strat", "who": "Mate", "n": 1, "detail": "B"},
            {"kind": "playbook", "what": "Playbook changed", "who": "adv1ce", "n": 1, "detail": ""},
            {"kind": "roster", "what": "Joined the roster", "who": None, "n": 1, "detail": "Neo"}]
    assert trp.changes_section(rows) == ["Strat book: 4 changes (adv1ce 3, Mate 1)", "Playbook: 1 changes (adv1ce 1)",
                                         "Neo: joined the roster"]
    days = [[{"name": "adv1ce", "kills": 9, "deaths": 1}, {"name": "Mate", "kills": 5, "deaths": 0}],
            [{"name": "Mate", "kills": 12, "deaths": 2}], [], [{"name": "adv1ce", "kills": 7, "deaths": 0}]]
    assert trp.daily_section(days) == ["adv1ce won 2 days, Mate won 1 day", "best session: Mate, 12 kills"]
    assert trp.daily_section([[], []]) == []
    assert trp.fit_section([{"name": "A", "role": "Lurker", "before": 40, "now": 62}]) == ["A: Lurker 40 → 62"]
    e = trp.embeds("Peek", "49", [], [], [], [], changes=["x"], daily=["y"], fit=["z"])
    names = [f["name"] for f in e[0]["fields"]]
    assert names == ["🏹 Daily range challenge", "📈 Role fit moved", "📝 Changes"]


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Earlier versions", "Who came", "Review at", "Plan a review", "Strat changes", "Review plans",
              "Older version of the playbook restored", "Review at {x}?"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 51, 0)
    assert "## 5.51.0" in (ROOT / "CHANGELOG.md").read_text()
