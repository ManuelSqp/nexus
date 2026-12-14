"""What went well (analysis/strengths.py): found by code, never by the model, kept apart from the findings."""
from nexus.analysis import strengths as st
from nexus.timeline import Event, Timeline, TRound

RED = [f"r{i}" for i in range(5)]
BLUE = [f"b{i}" for i in range(5)]


def kill(t, a, v, team):
    return Event(t=t, kind="kill", actor=a, target=v, team=team)


def tl(*rounds):
    team_of = {p: "Red" for p in RED} | {p: "Blue" for p in BLUE}
    return Timeline("m", "Bind", ["Red", "Blue"], team_of, {p: p.upper() for p in team_of}, list(rounds))


def test_each_kind():
    r1 = TRound(1, "Red", "Red", "Elimination", events=[
        kill(10, "r0", "b0", "Red"),                                   # opening
        kill(20, "b1", "r1", "Blue"), kill(22, "r2", "b1", "Red"),     # a trade, 2 s later
        Event(t=40, kind="plant", actor="r0", team="Red", detail="A")], buys={"Red": "eco", "Blue": "full buy"})
    # Red down to 1v2 and still wins: a clutch by r4
    r2 = TRound(2, "Red", "Blue", "Elimination", events=[
        kill(5, "b0", "r0", "Blue"), kill(6, "b0", "r1", "Blue"), kill(7, "b0", "r2", "Blue"), kill(8, "b1", "r3", "Blue"),
        kill(9, "b2", "b4", "Blue"), kill(12, "r4", "b0", "Red"), kill(15, "r4", "b1", "Red"),
        kill(18, "r4", "b2", "Red"), kill(20, "r4", "b3", "Red")], buys={"Red": "full buy", "Blue": "full buy"})
    r3 = TRound(3, "Red", "Blue", "Bomb defused", events=[
        Event(t=30, kind="plant", actor="b0", team="Blue", detail="B"), Event(t=60, kind="defuse", actor="r3", team="Red")])
    found = st.find(tl(r1, r2, r3), "Red")
    kinds = [(s["kind"], s["round"]) for s in found]
    assert ("opening", 1) in kinds and ("trade", 1) in kinds and ("post_plant", 1) in kinds and ("eco_win", 1) in kinds
    clutch = next(s for s in found if s["kind"] == "clutch")
    assert clutch["round"] == 2 and "from 1v" in clutch["text"] and clutch["players"] == ["r4"]
    assert ("retake", 3) in kinds and ("opening", 2) not in kinds


def test_focus_and_summary():
    r = TRound(1, "Red", "Red", "Elimination", events=[
        kill(10, "r0", "b0", "Red"), kill(20, "b1", "r1", "Blue"), kill(21, "r2", "b1", "Red"),
        kill(30, "b2", "r3", "Blue"), kill(31, "r0", "b2", "Red")])
    mine = st.find(tl(r), "Red", focus="r0")
    assert {s["kind"] for s in mine} == {"opening", "trade"} and all("r0" in s["players"] for s in mine)
    s = st.summary(st.find(tl(r), "Red"))
    assert s[0] == {"kind": "trade", "label": "Trades made", "n": 2, "rounds": [1]}
    assert st.summary([]) == []


def test_the_report_shows_them(app, monkeypatch):
    import json
    from helpers import setup_admin
    from test_findings import _run_with_model
    c = setup_admin(app)
    app.extensions["nexus"]["store"].set("coach_engine", "findings")
    j, _ = _run_with_model(app, c, monkeypatch, lambda n: {"headline": "h", "issues": []})
    rep = json.loads(open(j.json_path).read())
    assert rep["strengths"] and all(s["n"] >= 1 for s in rep["strengths"])
    html = open(j.html_path).read()
    assert ("What went well" in html) == bool(rep["strengths"])
    for s in rep["strengths"]:
        assert s["label"] in html
