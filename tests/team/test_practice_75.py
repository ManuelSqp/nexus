"""5.75: today's aim targets, strat rehearsal, the callout speed table, the utility timing drill button."""
from helpers import add_profile, setup_admin

from nexus.stats import aimtarget as at
from nexus.stats import callouts as co
from nexus.stats import rehearse as rh


def test_aimtarget():
    runs = [{"s": "grid", "score": v, "t": i} for i, v in enumerate([100, 100, 100, 100, 100, 110, 115, 120])]
    x = at.targets(runs, {"grid": "Grid flicks"})[0]
    assert x["name"] == "Grid flicks" and x["form"] == "up" and x["target"] == 122 and x["usual"] == 100
    runs = [{"s": "grid", "score": v, "t": i} for i, v in enumerate([100] * 6 + [80, 80, 80])]
    assert at.targets(runs)[0]["form"] == "down" and at.targets(runs)[0]["target"] == 100
    assert at.targets([{"s": "grid", "score": 1, "t": 1}] * 3) == []


def test_rehearse():
    data = {"steps": [{"name": "Setup", "call": "slow", "items": [{"t": "agent", "a": "Sova", "c": "us"}, {"t": "agent", "a": "Jett"},
                                                                 {"t": "smoke", "a": "Omen"}, {"t": "ab", "a": "Sova", "label": "dart"}]},
                      {"name": "Go", "items": [{"t": "agent", "a": "Raze", "c": "them"}]}]}
    assert rh.agents_of(data) == ["Sova", "Jett"]
    s = rh.steps_for(data, "Sova")
    assert s[0] == {"n": 1, "name": "Setup", "call": "slow", "mine": ["ability: dart"]} and s[1]["mine"] == []


def test_callout_board():
    b = co.board([("A", {"runs": [{"map": "Bind", "score": 900, "ms": 1500}, {"map": "Bind", "score": 1200, "ms": 1100}]}),
                  ("B", {"runs": [{"map": "Bind", "score": 1300}]}), ("C", {})], ["Bind", "Haven"])
    assert b == [{"map": "Bind", "rows": [{"name": "B", "best": 1300, "ms": None, "rounds": 1},
                                          {"name": "A", "best": 1200, "ms": 1100, "rounds": 2}]}]


def test_pages(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}], maps=["Bind"])
    sid = store.create_strat(tid, me.id, "Bind", "attack", "B rush", {"steps": [{"name": "Go", "call": "go go", "items": [
        {"t": "agent", "a": "Raze", "c": "us"}, {"t": "molly", "a": "Raze"}]}]})
    page = a.get(f"/teams/{tid}/strats/{sid}/rehearse").data.decode()
    assert "Rehearse: B rush" in page and '"call": "go go"' in page and "Raze" in page
    assert f"/strats/{sid}/rehearse" in a.get(f"/teams/{tid}/strats/{sid}").data.decode()
    assert 'id="s3-time-go"' in a.get(f"/teams/{tid}/strats/{sid}/3d").data.decode()
    from nexus.web.aim import _write
    sr = app.extensions["nexus"]["stats"]
    _write(sr.games(pa).path.parent / "callouts.json", {"runs": [{"map": "Bind", "score": 777, "ms": 1200}]})
    _write(sr.games(pa).path.parent / "trainer.json", {"runs": [{"s": "grid", "score": 100, "t": i, "d": "2026-12-01"} for i in range(6)]})
    assert "777" in a.get(f"/teams/{tid}/practice").data.decode().split('id="callout-board"')[1]
    assert 'id="aim-targets"' in a.get(f"/profiles/{pa}/today").data.decode()
