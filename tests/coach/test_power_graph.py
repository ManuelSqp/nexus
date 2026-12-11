"""The power graph (stats/power.py): each part of the formula on synthetic rounds, unknown rounds, the economy
weighting, and the chart in the report (SVG, the table fallback, the markers that link to the issues)."""
import json

import pytest

from nexus import timeline
from nexus.coach.engine import analyse, run_coach
from nexus.pipeline import load_match_from_file
from nexus.report import power_chart, render_report
from nexus.stats import power
from nexus.timeline import Event, Timeline, TRound

W = power.WEIGHTS
TEAM = {"me": "A", "mate": "A", "e1": "B", "e2": "B"}


def kill(t, actor, target):
    return Event(t, "kill", actor, target, team=TEAM.get(actor, ""))


def rnd(events, winner="A", buys=None, result="Elimination"):
    return TRound(1, winner, "A", result, events=events, buys=buys or {"A": "full buy", "B": "full buy"})


def parts(tr, who="me"):
    val, ps = power.round_power(tr, who, TEAM)
    return val, dict(ps)


def test_kills_opening_and_survival():
    val, ps = parts(rnd([kill(5, "me", "e1"), kill(30, "me", "e2")]))
    assert ps == {"2 kills": 2 * W["kill"], "first kill": W["opening_kill"], "survived": W["survived"],
                  "round won": W["won"]}
    assert val == pytest.approx(sum(ps.values()))


def test_opening_death_untraded_and_lost():
    val, ps = parts(rnd([kill(5, "e1", "me")], winner="B"))
    assert ps == {"died": W["death"], "first death": W["opening_death"], "died untraded": W["untraded"]}
    assert val == pytest.approx(W["death"] + W["opening_death"] + W["untraded"])


def test_trades_both_ways():
    # e1 kills mate, I kill e1 3 s later (a trade kill); e2 kills me, mate is dead: mine goes untraded
    tr = rnd([kill(5, "e1", "mate"), kill(8, "me", "e1"), kill(20, "e2", "me")], winner="B")
    _, ps = parts(tr)
    assert ps["1 trade kill"] == W["trade_kill"] and "died untraded" in ps and "first death" not in ps
    # mate's death was traded by me
    _, ps = parts(tr, "mate")
    assert "died untraded" not in ps and ps["first death"] == W["opening_death"]
    # a kill 6 s later is no trade
    _, ps = parts(rnd([kill(5, "e1", "mate"), kill(11, "me", "e1")]))
    assert not any("trade" in k for k in ps)


def test_plant_and_defuse():
    _, ps = parts(rnd([Event(40, "plant", "me", team="A"), Event(80, "defuse", "me", team="A")]))
    assert ps["planted"] == W["plant"] and ps["defused"] == W["defuse"]


def test_economy_weighting():
    eco = rnd([kill(5, "me", "e1"), kill(9, "e2", "me")], buys={"A": "eco", "B": "full buy"})
    full = rnd([kill(5, "me", "e1"), kill(9, "e2", "me")], buys={"A": "full buy", "B": "eco"})
    _, pe = parts(eco)
    _, pf = parts(full)
    assert pe["1 kill"] == pytest.approx(W["kill"] * (1 + 3 * power.ECON_STEP), abs=0.01)       # a kill on eco counts more
    assert pf["1 kill"] == pytest.approx(W["kill"] * (1 - 3 * power.ECON_STEP), abs=0.01)
    assert pf["died"] == pytest.approx(W["death"] * (1 + 3 * power.ECON_STEP), abs=0.01)        # a death on a full buy costs more
    assert "eco vs full buy" in pe and pe["eco vs full buy"] is None
    assert power.econ({"A": "pistol", "B": "pistol"}, "A", "B") == (1.0, 1.0, "pistol round")
    assert power.econ({}, "A", "B") == (1.0, 1.0, "economy unknown")


def test_unknown_round_is_a_gap_not_zero():
    tl = Timeline("m", "Ascent", ["A", "B"], TEAM, {}, [
        rnd([kill(5, "me", "e1")]),
        TRound(2, "", "A", "", events=[]),                    # no winner, no events: nothing known
        rnd([kill(5, "e1", "me")], winner="B", result="Bomb detonated"),
    ])
    tl.rounds[2].number = 3
    g = power.build(tl, "me", half=12)
    r1, r2, r3 = g["rounds"]
    assert r2["power"] is None and r2["team"] is None and r2["won"] is None and r1["power"] > 0
    assert (r1["how"], r3["how"], r3["won"]) == ("E", "S", False)
    assert power.build(tl, "nobody") is None
    chart = power_chart(g)
    assert chart["rounds"][1]["y"] is None and chart["you"].count("M") == 2      # the line breaks at round 2


def test_markers_follow_the_cited_findings():
    f = [{"id": "F1", "round": 2}, {"id": "F2", "round": 5}]
    assert power.marks(f, {"issues": [{"title": "Trade", "findings": ["F2"]}]}) == {5: [["issue-1", "Trade"]]}
    assert power.marks(f, None) == {2: [["findings", "What the data shows"]], 5: [["findings", "What the data shows"]]}


def test_report_shows_the_graph(synthetic, tmp_path):
    m = load_match_from_file(synthetic["match"])
    focus = next(iter(m.players))
    rep = run_coach(analyse(m, focus, None), None, mode="both")
    assert rep.findings, "the synthetic match has findings"
    fid, n = rep.findings[0]["id"], rep.findings[0]["round"]
    rep.coaching = {"issues": [{"title": "Died first", "confidence": "solid", "rounds": [n], "findings": [fid],
                                "what_happened": "x"}]}
    rep.power = power.build(timeline.of(m), focus, 12, rep.findings, rep.coaching)
    jp = tmp_path / "r.json"
    rep.save(jp)
    html = render_report(json.loads(jp.read_text()), tmp_path / "r.html").read_text()
    assert '<svg class="pw-svg"' in html and 'aria-label="Power graph of' in html
    assert 'class="pw-you"' in html and 'class="pw-team"' in html and 'id="pw-team"' in html
    assert "Power per round as a table" in html and f'id="pw-why-{len(m.rounds)}"' in html
    assert f'href="#issue-1" class="pw-mk" aria-label="Round {n}: Died first"' in html and 'id="issue-1"' in html
    assert 'class="timeline"' not in html                    # the graph replaces the strip of round squares


def test_chart_has_a_few_grid_lines_in_points():
    rounds = [{"n": i + 1, "power": v, "team": None} for i, v in enumerate([-16, 36, 82, 145, 60])]
    c = power_chart({"half": 12, "rounds": rounds})
    ticks = [t for _, t in c["ticks"]]
    assert 3 <= len(ticks) <= 8 and ticks[0] <= -16 and ticks[-1] >= 145 and 0 in ticks
