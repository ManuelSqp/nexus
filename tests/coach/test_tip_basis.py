"""5.143.0: what a tip rests on (evidence.Tip), links to the rounds behind it, and the page for one round."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import MATCH_ID, add_profile, setup_admin  # noqa: E402,F401

from nexus import report  # noqa: E402
from nexus.stats import rounds  # noqa: E402
from nexus.stats.evidence import REFS, Tip  # noqa: E402


def test_a_tip_is_a_string_that_knows_its_basis():
    t = Tip("Trade more.", 12, "deaths", [("m", i) for i in range(9)])
    assert t == "Trade more." and "Trade" in t and len(t.refs) == REFS and not t.solid
    assert Tip("x", 30).solid and not Tip("x", 14, "matches").solid


def test_round_notes_link_the_lost_rounds_newest_first():
    row = lambda i: {"source": "full", "match_id": f"m{i}", "started_at": f"2026-12-{i:02d}", "rounds": 2,  # noqa: E731
                     "econ": [[1, "attack", 0, 800, 800, 800], [13, "defense", i % 2, 800, 800, 800]]}
    notes = rounds.economy([row(i) for i in range(1, 7)])["notes"]
    pistol = next(n["text"] for n in notes if n["text"].startswith("Pistol"))
    assert pistol.n == 12 and pistol.unit == "rounds" and pistol.refs[0] == ("m6", 13, "") and pistol.refs[1] == ("m6", 1, "")
    assert ("m5", 13, "") not in pistol.refs                                   # that one was won


def test_round_numbers_in_the_coachs_text_open_the_round():
    h = str(report.round_refs("Died alone in R7 and in rounds 3, 5 and 99 <b>", {3, 5, 7}))
    assert h.count("openRound(") == 3 and "openRound(99)" not in h and "&lt;b&gt;" in h
    assert "openRound" not in str(report.round_refs("won 7 rounds, 50% of round 2-3", {2, 3, 7}))
    assert str(report.round_refs(None, set())) == ""


def test_the_round_page(app):
    c = setup_admin(app)
    pid = add_profile(c)
    r = c.get(f"/profiles/{pid}/round/{MATCH_ID}/3")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Coach this match" in html and f"/coach/{MATCH_ID}" in html and "Round 3" in html and 'data-t="' in html and "/round/" + MATCH_ID + "/4" in html
    assert c.get(f"/profiles/{pid}/round/{MATCH_ID}/99").status_code == 404
    assert c.get(f"/profiles/{pid}/round/not-a-match/1").status_code == 404
    assert c.get(f"/api/profiles/{pid}/round/{MATCH_ID}/3").status_code in (200, 404)     # 404: no map data here
    assert app.test_client().get(f"/profiles/{pid}/round/{MATCH_ID}/3").status_code in (302, 401)
