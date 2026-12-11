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
    acs = next(m for s in sk["skills"] for m in s["metrics"] if m["label"] == "ACS")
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
    assert 'id="skills"' in html and 'class="sk-shape"' in html and html.count('<details class="sk-row">') == 8
    assert "Aim and Movement come from replay files" in html                       # no replay: the hint
    assert "better than" in html and "Graded against" in html and 'aria-label="Skills: Aim' in html


def test_radar_skips_ungraded_skills():
    sk = [{"pct": 50}, {"pct": None}, {"pct": 100}, {"pct": 0}]
    rd = skills.radar(sk)
    assert len(rd["dots"]) == 3 and len(rd["axes"]) == 4 and len(rd["rings"]) == 4
    assert rd["dots"][2] == (rd["c"], rd["c"])                      # a real 0 sits in the centre


def test_profile_averages_the_games():
    row = {"match_id": "m0", "source": "full", "queue": "competitive", "tier": skills.tier_name(20), "rounds": 20,
           "acs": 200.0, "adr": 140.0, "kills": 14, "deaths": 14, "assists": 6, "shots": [20, 70, 10], "kast": 14,
           "fk": 2, "fd": 2, "power": {"score": 0.5}, "peers": [peer(20, 100 + 5 * i) for i in range(40)]}
    rows = [row, {**row, "match_id": "m1", "acs": 300.0}, {**row, "match_id": "m2", "queue": "unrated"}]
    pr = skills.profile(rows)
    acs = next(m for s in pr["skills"] for m in s["metrics"] if m["label"] == "ACS")
    pcts = [skills.percentile(v, [100 + 5 * i for i in range(40)], True) for v in (200, 300)]
    assert pr["games"] == 2 and acs["value"] == "250" and acs["pct"] == round(sum(pcts) / 2)   # unrated left out
    assert [s["name"] for s in pr["skills"]] == ["Aim", "Precision", "Movement", "Impact", "Entry", "Teamplay",
                                                  "Game sense", "Round swing"]
    assert skills.profile([{**row, "peers": []}]) is None
