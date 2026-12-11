"""Home as a player profile: the match score on game rows (stats/power.py), the header, the rating card with the
W/L strip, and the match history by day with each game's coaching state."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, setup_admin  # noqa: E402

from nexus.pipeline import load_match_from_file  # noqa: E402
from nexus.stats import games  # noqa: E402


def _rows(synthetic):
    m = load_match_from_file(synthetic["match"])
    full = games.row_from_match(m, m.find_player("adv1ce", "LFT").puuid, None)
    stored = {"match_id": "old-1", "started_at": "2026-01-02T20:00:00Z", "queue": "competitive", "map": "Bind",
              "agent": "Jett", "won": 0.0, "score": "9-13", "rounds": 22, "kills": 12, "deaths": 16, "assists": 3,
              "acs": 190.0, "source": "stored"}
    return full, stored


def test_rows_carry_the_match_score(synthetic):
    full, _ = _rows(synthetic)
    pw = full["power"]
    assert full["v"] == games.ROW_VERSION == 8 and pw["rounds"] > 0
    assert abs(sum(pw["parts"].values()) - pw["score"]) < 0.05           # the score is the sum of its parts
    assert set(pw["parts"]) <= {"kill", "first kill", "trade kill", "died", "first death", "died untraded",
                                "survived", "planted", "defused", "round won"}


def test_home_shows_the_profile(app, synthetic, monkeypatch):
    c = setup_admin(app)
    pid = add_profile(c)
    full, stored = _rows(synthetic)
    sr = app.extensions["nexus"]["stats"]
    sr.games(pid).save({"version": 1, "updated": "2026-12-10T18:00:00+00:00", "puuid": "",
                        "games": {full["match_id"]: full, "old-1": stored}})
    page = c.get("/").data.decode()
    assert 'class="pf"' in page and "adv1ce" in page and f'action="/profiles/{pid}/stats/import"' in page
    assert "Match history" in page and "Last updated" in page and 'class="pf-wl"' in page
    assert f'href="/profiles/{pid}/coach/{full["match_id"]}">Coach it' in page        # a full match can be coached
    assert "/coach/old-1" not in page and ">–</b>" in page                            # a summary row: no score
    assert "%+.1f</b>" % full["power"]["score"] in page
    # a coached match links its report instead
    store = app.extensions["nexus"]["store"]
    monkeypatch.setattr(store, "jobs", lambda p, n=50: [SimpleNamespace(match_id=full["match_id"], status="done", id="j1")])
    page = c.get(f"/?p={pid}").data.decode()
    assert 'href="/jobs/j1/report"' in page and "Coach it" not in page
    assert "Your players" in page                                                     # the rest of Home stays
