"""5.70: moving practice to your own player, and match day: here & calling, the pistol plan, their comp and ults,
the half-time recap, the worst habit in check-ins (and its push), and the "not here yet" reminder."""

from helpers import add_profile, setup_admin

from nexus.stats import aimmove as amv
from nexus.stats import checkins as ck
from nexus.stats import matchday as mdy
from nexus.stats import reminders as rm


def test_aimmove():
    src = {"runs": [{"t": 2, "s": "a"}, {"t": 1, "s": "b"}], "sensfind": [{"t": 3}], "setup": {"sens": 0.3}}
    dst = {"runs": [{"t": 1, "s": "b"}, {"t": 5, "s": "c"}]}
    assert amv.merge_lists(src, dst, amv.TRAINER_LISTS) == 2
    assert [r["t"] for r in dst["runs"]] == [1, 2, 5] and dst["sensfind"] == [{"t": 3}]
    assert src["runs"] == [] and src["setup"] == {"sens": 0.3}
    assert amv.counts(dst, {"kovaaks": [1]}) == {"runs": 3, "sens": 1, "kovaaks": 1}


def test_move_page(app):
    a = setup_admin(app)
    pa, pb = add_profile(a, "Mate", "#EU1"), add_profile(a, "adv1ce", "#LFT")
    sr = app.extensions["nexus"]["stats"]
    from nexus.web.aim import _read, _write
    _write(sr.games(pa).path.parent / "trainer.json", {"runs": [{"t": 1, "s": "x", "score": 9, "d": "2026-12-01"}]})
    _write(sr.games(pa).path.parent / "aim.json", {"kovaaks": [{"s": "Tile Frenzy", "t": 1, "d": "2026-12-01", "score": 5}]})
    page = a.get(f"/profiles/{pa}/trainer").data.decode()
    assert 'id="move-runs"' in page and "1 runs" in page
    assert a.post(f"/profiles/{pa}/trainer/move", data={"to": str(pa)}).status_code == 403
    r = a.post(f"/profiles/{pa}/trainer/move", data={"to": str(pb)})
    assert r.status_code == 302 and f"/profiles/{pb}/trainer" in r.headers["Location"]
    assert _read(sr.games(pb).path.parent / "trainer.json", {})["runs"][0]["score"] == 9
    assert _read(sr.games(pb).path.parent / "aim.json", {})["kovaaks"][0]["score"] == 5
    assert 'id="move-runs"' not in a.get(f"/profiles/{pa}/trainer").data.decode()


def test_halftime_and_ults():
    W, L = {"won": True}, {"won": False}
    assert mdy.halftime([W, L], "attack") is None
    rounds = [L, L, L, W, L, {"won": False, "plant": True}, W, W, L, W, L, L]
    h = mdy.halftime(rounds, "attack", {"attack": ["Ascent attack: they plant B 70%"], "defense": ["x defense"]})
    assert h["score"] == "4–8" and h["full"] and h["run"] == 3 and h["next_side"] == "defense"
    assert h["lost"][0] == {"n": 1, "side": "attack", "kind": "pistol", "plant": False}
    assert h["lost"][1]["kind"] == "after a lost pistol"
    assert any("Lost the pistol" in x for x in h["lines"]) and any("3 losses in a row" in x for x in h["lines"])
    assert h["them_next"] == ["Ascent attack: they plant B 70%"]
    assert mdy.their_lines(["Bind defense: they lose most retakes", "Bind attack: fast executes"]) == \
        {"attack": ["Bind attack: fast executes"], "defense": ["Bind defense: they lose most retakes"]}
    u = {x["agent"]: x for x in mdy.ults(["Jett", "Reyna", "Viper"], {"Jett": 6}, 8)}
    assert u["Jett"]["up"] == "no" and u["Reyna"]["up"] == "yes" and u["Viper"]["up"] == "yes"   # 7×1.4=9.8 ≥ 9
    assert u["Jett"]["since"] == 2
    assert mdy.clean_comp(["Jett", "Jett", "Nobody", "Sova"], {"Jett", "Sova"}) == ["Jett", "Sova"]
    s = {"maps": {"Ascent": {"comps": [{"agents": ["Jett", "Sova"], "games": 3}]}}, "comps": [],
         "players": [{"name": "Foo", "agents": [{"agent": "Jett", "games": 4}]}]}
    ci = mdy.comp_info(s, "Ascent", ["Sova", "Jett"])
    assert ci["on_map"] == 3 and ci["players"] == [("Sova", ""), ("Jett", "Foo")] and ci["new"] == ["Sova"]


def test_checkin_habits(tmp_path):
    ck.record(tmp_path, "m1", 1, None, 3, 4, "", None, "Peeking alone")
    ck.record(tmp_path, "m1", 2, None, 3, 4, "", None, "peeking  alone")
    ck.record(tmp_path, "m2", 1, None, 3, 4, "", None, "no utility on retakes")
    d = ck.load(tmp_path)
    assert ck.summary(d["m1"])["habits"] == [(1, "Peeking alone"), (2, "peeking  alone")]
    hs = dict(ck.habits(d))
    assert len(hs) == 2 and 2 in hs.values()


def test_late_reminder():
    s = {"yes": [{"pid": 1, "name": "A"}, {"pid": 2, "name": "B"}], "maybe": [{"pid": 3, "name": "C"}], "ready": [2]}
    assert [m["pid"] for m in rm.who_of({"who": "late"}, s, [])] == [1, 3]
    assert any(p["who"] == "late" for p in rm.PRESETS)


def test_checkin_users(app):
    from nexus.web.premierjobs import checkin_users
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "user_id": me.id}])
    assert checkin_users(store, store.team(tid)) == [me.id]


def test_matchday_api(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Mate", "#EU1")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "user_id": me.id}, {"pid": pb, "kind": "starter"}],
                      maps=["Ascent", "Bind"])
    page = a.get(f"/teams/{tid}/match?map=Ascent").data.decode()
    assert 'id="md-here"' in page and 'id="pistol"' in page and 'id="md-comp"' in page and "Jett" in page
    api = f"/api/teams/{tid}/matchday"
    d = a.post(api, json={"act": "ready"}).get_json()
    assert d["ready"] == ["adv1ce"] and d["round"] == 1
    d = a.post(api, json={"act": "caller", "half": 1, "pid": pb}).get_json()
    assert d["caller"]["name"] == "Mate"
    assert a.post(api, json={"act": "caller", "half": 1, "pid": 99999}).status_code == 400
    d = a.post(api, json={"act": "comp", "agents": ["Jett", "Viper", "Nope"]}).get_json()
    assert d["comp"] == ["Jett", "Viper"] and len(d["ults"]) == 2
    for _ in range(5):
        a.post(f"/api/teams/{tid}/buy", json={"act": "lost"})
    d = a.post(api, json={"act": "ult", "agent": "Jett"}).get_json()
    j = next(u for u in d["ults"] if u["agent"] == "Jett")
    assert j["since"] == 0 and j["up"] == "no" and d["half"]["score"] == "0–5"
    a.post(f"/api/teams/{tid}/buy", json={"act": "reset"})
    d = a.get(api).get_json()
    assert d["comp"] == [] and d["caller"]["pid"] is None and d["ready"] == ["adv1ce"]
    assert a.post(api, json={"act": "nope"}).status_code == 400
    r = a.post(f"/teams/{tid}/match/pistol", data={"map": "Ascent", "side": "attack", "buy": "Ghost + shields", "plan": "5 B"})
    assert r.status_code == 302
    assert "Ghost + shields" in a.get(f"/teams/{tid}/match?map=Ascent").data.decode()
    assert a.post(f"/teams/{tid}/match/pistol", data={"map": "Haven", "side": "attack", "buy": "x"}).status_code == 400
