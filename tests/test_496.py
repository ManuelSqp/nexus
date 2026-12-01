"""4.96: the strat book's kinds (execute, default, retake…), each agent's job, the strat quiz, call cards, retake
boards per site and the strat of the week (stats/stratbook.py)."""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import stratbook as sb  # noqa: E402

ROOT = Path(__file__).parent.parent


def board(*agents, call="1:20 smokes"):
    return {"steps": [{"name": "Setup", "call": call, "items": [{"t": "agent", "id": f"a{i}", "a": a, "x": 0.1 * i, "y": 0.5}
                                                               for i, a in enumerate(agents)]}], "notes": ""}


def test_kinds_jobs_quiz():
    assert sb.kind_of({}, "B retake slow", "defense") == ("retake", False)
    assert sb.kind_of({}, "A split", "attack") == ("execute", False)
    assert sb.kind_of({}, "Mid default", "attack") == ("default", False)
    assert sb.kind_of({"kind": "fake"}, "x", "attack") == ("fake", True)
    assert sb.kind_of({"kind": "retake"}, "x", "attack") == ("execute", False)       # not an attack kind
    d = board("Sova", "Jett", "Omen")
    assert sb.agents_on(d) == ["Sova", "Jett", "Omen"]
    assert sb.clean_jobs({"Sova": "  recon  A main ", "Viper": "x", "Jett": ""}, sb.agents_on(d)) == {"Sova": "recon A main"}
    strats = [{"id": 1, "name": "A split", "map": "Lotus", "side": "attack",
               "data": {**d, "jobs": {"Sova": "Recon A main", "Jett": "Dash site", "Omen": "Smoke tree"}}},
              {"id": 2, "name": "B rush", "map": "Lotus", "side": "attack", "data": {**d, "jobs": {"Sova": "Drone B"}}}]
    qs = sb.quiz(strats, rng=random.Random(1))
    assert len(qs) == 3 and all(q["sid"] == 1 for q in qs)                   # one job only: no questions
    q = next(q for q in qs if q["agent"] == "Sova")
    assert q["options"][q["answer"]] == "Recon A main" and len(q["options"]) == 4 and "Drone B" in q["options"]
    b = sb.quiz_board({"7": {"1": [3, 4]}, "8": {"1": [1, 4], "2": [1, 1]}}, {"7": "Ka", "8": "Obi"})
    assert b == [{"name": "Ka", "right": 3, "asked": 4, "pct": 75}, {"name": "Obi", "right": 2, "asked": 5, "pct": 40}]
    rb = sb.retake_boards("Lotus", {"A": (0.2, 0.3), "B": (0.5, 0.5), "Mid": (0.4, 0.4)})
    assert [x["name"] for x in rb] == ["A retake", "B retake"] and rb[0]["data"]["kind"] == "retake"
    assert [s["name"] for s in rb[0]["data"]["steps"]] == ["Info", "Utility", "Entry", "Defuse"]
    c = sb.card(strats[0])
    assert c["kind"] == "Execute" and c["calls"] == [{"step": "Setup", "call": "1:20 smokes"}] and c["jobs"]["Jett"] == "Dash site"
    assert sb.week_pick(strats, {1: {"ran": 5}, 2: {"ran": 1}}, "Lotus")["id"] == 2
    assert sb.week_pick(strats, {}, "Bind") is None


def test_pages(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    uid = store.user_by_name("manuel").id
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, maps=["Lotus"])
    sid = store.create_strat(tid, uid, "Lotus", "attack", "A split", board("Sova", "Jett"))
    page = c.get(f"/teams/{tid}/strats/{sid}").data.decode()
    assert 'id="jobs"' in page and 'name="job_0"' in page and "What Sova does in this strat" in page
    c.post(f"/teams/{tid}/strats/{sid}/meta", data={"kind": "default", "jobs": "1", "job_0": "Recon A main", "job_1": "Dash in"})
    d = store.strat(sid)["data"]
    assert d["kind"] == "default" and d["jobs"] == {"Sova": "Recon A main", "Jett": "Dash in"}
    # the editor's save keeps kind and jobs (it never sends them)
    r = c.post(f"/api/teams/{tid}/strats/{sid}", json={"data": {**board("Sova", "Jett"), "jobs": {"Sova": "hacked"}}})
    assert r.status_code == 200 and store.strat(sid)["data"]["jobs"]["Sova"] == "Recon A main" and store.strat(sid)["data"]["kind"] == "default"
    # the strat book: kinds, counts, the strat of the week (suggested), the tools
    page = c.get(f"/teams/{tid}/strats").data.decode()
    assert "Strat of the week" in page and "A split" in page and "Call cards" in page and "Make retake boards" in page
    assert "1 default" in page and ">Default<" in page and "2 jobs written" in page
    assert "A split" in c.get(f"/teams/{tid}/strats?kind=default").data.decode()
    assert 'class="scard-w"' not in c.get(f"/teams/{tid}/strats?kind=retake").data.decode()
    c.post(f"/teams/{tid}/strats/week", data={"sid": str(sid)})
    assert store.team(tid).sync_info["strat_week"]["sid"] == sid
    assert "Strat of the week" in c.get(f"/teams/{tid}/practice").data.decode()
    # quiz: two questions, answers saved per user
    page = c.get(f"/teams/{tid}/strats/quiz").data.decode()
    assert page.count('class="sq-q"') == 2 and "what does <b>Sova</b> do?" in page
    r = c.post(f"/api/teams/{tid}/strats/quiz", json={"answers": [{"sid": sid, "right": True}, {"sid": sid, "right": False}, {"sid": 999, "right": True}]})
    assert r.get_json()["saved"] == 2 and store.team(tid).sync_info["strat_quiz"][str(uid)][str(sid)] == [1, 2]
    assert "50 %" in c.get(f"/teams/{tid}/strats/quiz").data.decode()
    # call cards
    page = c.get(f"/teams/{tid}/strats/cards?map=Lotus").data.decode()
    assert "1:20 smokes" in page and "Recon A main" in page and "window.print()" in page
    # retake boards (the synthetic map's sites)
    r = c.post(f"/teams/{tid}/strats/retakes", data={"map": "Lotus"})
    assert r.status_code == 302
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 96, 0)
    assert json.loads(json.dumps(sb.KINDS))["retake"] == "Retake"
