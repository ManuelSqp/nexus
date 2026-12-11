"""The report's skills (stats/skills.py): percentiles against players of your rank in your own lobbies, grades,
too few to grade, and the radar section in the report."""
import json

from nexus.coach.engine import analyse, run_coach
from nexus.pipeline import load_match_from_file
from nexus.report import render_report
from nexus.stats import games, skills


def peer(tier, acs, hs=0.2, fk=1, fd=1, score=50):
    return [tier, acs, 0.7, 0.7, 0.3, 140.0, hs, 0.7, fk, fd, score]


def test_percentile_and_grades():
    xs = list(range(100))
    assert skills.percentile(90, xs, True) == 90.5 and skills.percentile(90, xs, False) == 9.5
    assert [skills.grade(p) for p in (95, 70, 50, 20, 3, None)] == ["S", "A", "B", "C", "D", None]


def test_build_grades_against_your_rank_only(synthetic):
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    row = games.row_from_match(m, me.puuid, None)
    tier = skills.tier_name(20)
    stored = [{"match_id": f"g{i}", "source": "full", "rounds": 20,
               "peers": [peer(20, 150 + i), peer(21, 250), peer(10, 999)]} for i in range(40)]
    stored.append({**row, "peers": [peer(20, 9999)] * 50})          # this match itself: not part of the yardstick
    sk = skills.build(row, 55, tier, stored)
    acs = sk["skills"][0]["metrics"][0]
    assert sk["peers"] == 80 and acs["n"] == 80                     # Iron-level players (tier 10) left out
    assert acs["pct"] == round(skills.percentile(row["acs"], [150 + i for i in range(40)] + [250] * 40, True))
    assert acs["grade"] == skills.grade(acs["pct"]) and sk["overall"] is not None and sk["grade"]
    few = skills.build(row, 55, tier, stored[:10])                  # 20 player-games: too few
    assert all(s["pct"] is None for s in few["skills"]) and few["overall"] is None
    assert skills.build(row, 55, "", stored) is None


def test_report_shows_the_radar(synthetic, tmp_path):
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    rep = run_coach(analyse(m, me.puuid, None), None, mode="both")
    stored = [{"match_id": f"g{i}", "source": "full", "rounds": 20, "peers": [peer(20, 100 + 5 * i, score=30 + i)]}
              for i in range(40)]
    rep.skills = skills.build(games.row_from_match(m, me.puuid, None), 60, skills.tier_name(20), stored)
    jp = tmp_path / "r.json"
    rep.save(jp)
    html = render_report(json.loads(jp.read_text()), tmp_path / "r.html").read_text()
    assert 'id="skills"' in html and 'class="sk-shape"' in html and html.count('<details class="sk-row">') == 6
    assert "better than" in html and "Graded against" in html and 'aria-label="Skills: Impact' in html


def test_radar_skips_ungraded_skills():
    sk = [{"pct": 50}, {"pct": None}, {"pct": 100}, {"pct": 0}]
    rd = skills.radar(sk)
    assert len(rd["dots"]) == 3 and len(rd["axes"]) == 4 and len(rd["rings"]) == 4
    assert rd["dots"][2] == (rd["c"], rd["c"])                      # a real 0 sits in the centre
