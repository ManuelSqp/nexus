"""5.157.0: Ask the coach looks up the team, teammates, buys and training."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import _premier_team, make_user, setup_admin  # noqa: E402

from nexus import docstore  # noqa: E402
from nexus.assist import teamtools as tt  # noqa: E402
from nexus.assist.coachtools import Look  # noqa: E402
from nexus.coach.tooluse import ToolError, as_text  # noqa: E402
from nexus.pipeline import load_match_from_file  # noqa: E402
from nexus.web import coachteam  # noqa: E402

BOARD = {"steps": [{"name": "Setup", "call": "Smoke CT, go", "items": [{"t": "agent", "a": "Omen", "x": 100, "y": 900, "c": "us"}, {"t": "ab", "a": "Omen", "s": "Ability2", "x": 900, "y": 1, "c": "us"},
                                                                    {"t": "agent", "a": "Jett", "x": 900, "y": 1, "c": "them"}, {"t": "text", "s": "hi", "x": 1, "y": 1}]}],
         "jobs": {"Omen": "Smoke CT at 1:20"}, "notes": "Fast"}


def _t(**kw):
    look = Look([], Path("/x"), "", None)
    base = dict(strats=lambda: [{"name": "A split", "map": "Ascent", "side": "attack", "data": BOARD, "rate": "3 of 4 won"},
                                *({"name": f"B {i}", "map": "Bind", "side": "defense", "data": {}, "rate": ""} for i in range(4))],
                where=lambda m, x, y: "A Main" if x < 500 else "A Site", ability=lambda a, s: "Dark Cover")
    return tt.TeamLook(look, "Reds", [{"pid": 1, "name": "Me", "me": True}, {"pid": 2, "name": "Burn", "agents": "Omen"}], **{**base, **kw})


def test_strats():
    t = _t()
    s = t.look_at_strats({"name": "a SPLIT"})["strats"][0]
    assert s == {"strat": "A split", "map": "Ascent", "side": "attack", "kind": "execute", "how_it_went": "3 of 4 won",
                 "steps": [{"step": "Setup", "call": "Smoke CT, go", "on_the_board": ["Omen: A Main", "Omen Dark Cover: A Site", "enemy Jett: A Site"]}],
                 "jobs": {"Omen": "Smoke CT at 1:20"}, "notes": "Fast"}
    every = t.look_at_strats({})
    assert len(every["strats"]) == 5 and "steps" not in every["strats"][0] and "note" in every
    assert len(t.look_at_strats({"maps": ["bind"], "side": "defense"})["strats"]) == 4
    with pytest.raises(ToolError, match="A split"):
        t.look_at_strats({"name": "nope"})
    with pytest.raises(ToolError, match="empty"):
        _t(strats=lambda: []).look_at_strats({})


def test_team():
    t = _t(week=lambda: {"map": "Lotus"}, comp=lambda m: ["Omen", "Jett"] if m == "Lotus" else [], rules=lambda: ["Nobody peeks alone."])
    o = t.look_at_team({"what": "overview"})
    assert o["team"] == "Reds" and o["players"][1] == {"name": "Burn", "agents": "Omen"} and o["strats_per_map_and_side"]["Bind defense"] == 4 and o["this_week"] == {"map": "Lotus"}
    assert t.look_at_team({"what": "comp"}) == {"map": "Lotus", "comp": ["Omen", "Jett"]} and "no comp" in t.look_at_team({"what": "comp", "map": "Bind"})["comp"]
    assert t.look_at_team({"what": "rules"}) == {"rules": ["Nobody peeks alone."]} and t.look_at_team({"what": "practice"})["practice_plan"].startswith("no plan")
    with pytest.raises(ToolError, match="Which map"):
        _t().look_at_team({"what": "comp"})
    with pytest.raises(ToolError, match="Teammates: Burn"):
        t.look_at_teammate({"name": "Nobody"})
    with pytest.raises(ToolError, match="No matches with Burn"):
        t.look_at_teammate({"name": "burn"})


def test_buys():
    look = Look([], Path("/x"), "", None)
    ms = [{"match_id": "a", "map": "Bind", "date": "2026-12-01", "round": 4, "verdict": "bad", "line": "Forced"}, {"match_id": "b", "map": "Lotus", "date": "", "round": 2, "verdict": "good", "line": "Saved"}]
    buys, train = tt.own_tools(look, lambda: {"marks": ms}, lambda: {})
    assert buys.run({"maps": ["bind"]})["worst_first"] == ["M1 R4 Bind: Forced"] and buys.run({})["by_verdict"] == {"good": 1, "risky": 0, "bad": 1}
    with pytest.raises(ToolError):
        buys.run({"maps": ["Haven"]})
    assert "nothing trained" in train.run({})


@pytest.mark.parametrize("lang", ["English"])
def test_with_a_real_team(app, monkeypatch, lang):
    c = setup_admin(app)
    tid = _premier_team(app, c, monkeypatch)
    ext = app.extensions["nexus"]
    store, sr = ext["store"], ext["stats"]
    uid = store.user_by_name("manuel").id
    t = store.team(tid)
    pids = [m["pid"] for m in t.member_list if m["kind"] == "starter"]
    p = store.profile(pids[0])
    assert coachteam.team_of(store, uid, pids[0]).id == tid and coachteam.team_of(store, uid, 9999) is None
    make_user(app, c, "burn")
    assert coachteam.team_of(store, store.user_by_name("burn").id, pids[0]) is None                  # not on the team: no team look-ups
    store.create_strat(tid, uid, "Ascent", "attack", "A split", BOARD)
    store.create_strat(tid, uid, "Ascent", "attack", "vs them", {"prep": {"auto": True}, "steps": []})
    docstore.write(sr.team_dir(tid) / "rules.json", [{"id": "1", "cat": "rounds", "text": "Nobody peeks alone.", "in": True}, {"id": "2", "cat": "rounds", "text": "Only suggested", "in": False}])
    store.add_team_note(tid, uid, "Practise retakes", map_name="Ascent")
    c.get(f"/teams/{tid}/practice")                                                                    # makes this week's plan
    look = Look(sr.games(p.id).rows(), store.data_dir / "cache", sr.games(p.id).load()["puuid"], load_match_from_file)
    team = coachteam.team_look(app, store, sr, look, t, p, lambda i, n: None)                         # outside a page request, like in the background
    look.more = team.tools() + coachteam.player_tools(app, store, sr, look, p, ext["buy_marks"])
    by = {x.name: x for x in look.tools()}
    assert len(by) == 9 and all(len(as_text(by["look_at_team"].run({"what": w, "map": "Ascent"}))) > 5 for w in by["look_at_team"].params["what"]["enum"])
    assert by["look_at_team"].run({"what": "rules"}) == {"rules": ["Nobody peeks alone."]} and "Practise retakes" in by["look_at_team"].run({"what": "notes"})["team_notes"][0]
    assert by["look_at_team"].run({"what": "practice"})["practice_plan"][0]["items"]
    assert [s["strat"] for s in by["look_at_strats"].run({})["strats"]] == ["A split"]
    mate = store.profile(pids[1])
    d = by["look_at_teammate"].run({"name": mate.name})
    assert d["matches_together"] >= 1 and all(x.startswith("M") for x in d["the_player_not_traded_in"])
    assert isinstance(as_text(by["look_at_training"].run({})), str)
    try:
        assert "worst_first" in by["check_buys"].run({})
    except ToolError:
        pass
    assert c.get(f"/profiles/{p.id}/buys").status_code == 200
    json.dumps([x.schema for x in by.values()])
