"""5.88: thumbs on strats and comps, the call library, season goals every 5 games."""
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin


def _team(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}], maps=["Bind"])
    return a, store, me, tid


def test_rate(app):
    a, store, me, tid = _team(app)
    sid = store.create_strat(tid, me.id, "Bind", "attack", "B rush", {})
    a.post(f"/teams/{tid}/rate", data={"key": f"strat:{sid}", "v": "1", "back": f"/teams/{tid}/strats"})
    a.post(f"/teams/{tid}/rate", data={"key": f"strat:{sid}", "v": "1", "c": "Fast and loud", "back": f"/teams/{tid}/strats"})
    r = store.team(tid).sync_info["ratings"][f"strat:{sid}"][str(me.id)]
    assert r["v"] == 1 and r["c"] == "Fast and loud"
    a.post(f"/teams/{tid}/rate", data={"key": f"strat:{sid}", "v": "1"})                        # again: taken back
    assert store.team(tid).sync_info["ratings"][f"strat:{sid}"][str(me.id)]["v"] == 0
    assert a.post(f"/teams/{tid}/rate", data={"key": "x:1", "v": "1"}).status_code == 400
    assert a.post(f"/teams/{tid}/rate", data={"key": "comp:Bind", "v": "-1"}).status_code == 302
    page = a.get(f"/teams/{tid}/strats").data.decode()
    assert "Fast and loud" in page


def test_calls(app):
    a, store, me, tid = _team(app)
    page = a.get(f"/teams/{tid}/calls").data.decode()
    assert "Rotate" in page and "data-say" in page
    a.post(f"/teams/{tid}/calls", data={"act": "add", "text": "Heaven crunch", "means": "Two go heaven", "map": "Bind"})
    a.post(f"/teams/{tid}/calls", data={"act": "remove", "id": "s0"})
    page = a.get(f"/teams/{tid}/calls?map=Bind").data.decode()
    assert "Heaven crunch" in page and ">Rotate<" not in page and "Bring back the 1" in page


def test_season_goals(app, monkeypatch):
    a, store, me, tid = _team(app)
    a.post(f"/teams/{tid}/season-goals", data={"act": "add", "text": "Reach Contender"})
    sg = store.team(tid).sync_info["season_goals"]
    gid = sg["goals"][0]["id"]
    m = lambda i, won: (NS(started_at=f"2099-01-0{i}", rounds=[NS(winning_team="Red" if won else "Blue")] * 3), "Red")   # noqa: E731
    app.extensions["nexus"]["team_data"] = lambda t: {"matches": [m(i, i % 2) for i in range(1, 7)]}
    page = a.get(f"/teams/{tid}/goals").data.decode()
    assert "Reach Contender" in page and "time to look at them" in page
    a.post(f"/teams/{tid}/season-goals", data={"act": "check", f"g_{gid}": "1"})
    c = store.team(tid).sync_info["season_goals"]["checks"]
    assert len(c) == 1 and c[0]["games"] == 6 and c[0]["votes"][str(me.id)] == {gid: 1}
    assert "1 on track" in a.get(f"/teams/{tid}/goals").data.decode()


def test_season_goal_votes_with_an_all_digit_id(app, monkeypatch):
    """A goal id is token_hex(3); about 1 in 16 is all digits ("482913"). Jinja's map(attribute=...) read such an id as
    a list index, so the goal showed 0 votes on the goals page and the season report (and test_season_goals failed
    now and then). The votes are counted in season_view now."""
    a, store, me, tid = _team(app)
    import nexus.web.teamtogether as tt
    with monkeypatch.context() as mp:
        mp.setattr(tt.secrets, "token_hex", lambda n=None: "482913")
        a.post(f"/teams/{tid}/season-goals", data={"act": "add", "text": "Reach Contender"})
    gid = store.team(tid).sync_info["season_goals"]["goals"][0]["id"]
    assert gid == "482913"
    m = lambda i, won: (NS(started_at=f"2099-01-0{i}", rounds=[NS(winning_team="Red" if won else "Blue")] * 3), "Red")   # noqa: E731
    app.extensions["nexus"]["team_data"] = lambda t: {"matches": [m(i, i % 2) for i in range(1, 7)]}
    a.post(f"/teams/{tid}/season-goals", data={"act": "check", f"g_{gid}": "1"})
    assert "last look: 1 on track · 0 not" in a.get(f"/teams/{tid}/goals").data.decode()
    assert "1 on track · 0 not yet" in a.get(f"/teams/{tid}/season-report").data.decode()
