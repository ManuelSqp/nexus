"""Match history tags (stats/games.py): MVP / Team MVP, aces, a won 1vX clutch, flawless rounds."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, setup_admin  # noqa: E402

from nexus.pipeline import load_match_from_file  # noqa: E402
from nexus.stats import games  # noqa: E402


def test_tags_from_a_row():
    assert games.tags({}) == []
    assert games.tags({"mvp": 2, "aces": 1, "clutch": {"1": [3, 3], "3": [1, 1], "4": [1, 0]}, "flawless": 2}) == \
        ["MVP", "Ace", "1v3 clutch", "2 flawless"]
    assert games.tags({"mvp": 1, "aces": 2, "flawless": 1}) == ["Team MVP", "2 aces", "Flawless"]


def test_rows_from_a_match_carry_them(synthetic):
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    row = games.row_from_match(m, me.puuid, None)
    assert row["v"] == games.ROW_VERSION == 12 and set(row) >= {"mvp", "aces", "flawless"}
    best = max(m.players.values(), key=lambda p: p.score)
    team_best = max((p for p in m.players.values() if p.team == me.team), key=lambda p: p.score)
    assert row["mvp"] == (2 if best.puuid == me.puuid else 1 if team_best.puuid == me.puuid else 0)
    assert row["aces"] == sum(1 for r in m.rounds if sum(k.killer == me.puuid for k in r.kills) >= 5)
    assert row["flawless"] == sum(1 for r in m.rounds if r.winning_team == me.team
                                  and not any(k.victim_team == me.team for k in r.kills))


def test_home_shows_the_tags(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    m = load_match_from_file(synthetic["match"])
    full = games.row_from_match(m, m.find_player("adv1ce", "LFT").puuid, None)
    full.update(mvp=2, aces=1, flawless=0, clutch={"2": [1, 1]})
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "2026-12-10T18:00:00+00:00",
                                                      "puuid": "", "games": {full["match_id"]: full}})
    page = c.get("/").data.decode()
    assert '<span class="pf-tag mvp">MVP</span>' in page and '<span class="pf-tag">Ace</span>' in page
    assert '<span class="pf-tag">1v2 clutch</span>' in page and "flawless" not in page


def test_lobby_rank():
    from nexus.stats.rank import tier_name, tier_id
    g2, p1 = tier_id("Gold 2"), tier_id("Platinum 1")
    assert games.lobby_rank({}) == "" and games.lobby_rank({"own_tier": None, "opp_tier": None}) == ""
    assert games.lobby_rank({"own_tier": g2, "opp_tier": None}) == "Gold 2"
    assert games.lobby_rank({"own_tier": g2, "opp_tier": p1}) == tier_name(round((g2 + p1) / 2))


def test_home_shows_the_lobby_rank(app, synthetic):
    from nexus.stats.rank import tier_id
    c = setup_admin(app)
    pid = add_profile(c)
    m = load_match_from_file(synthetic["match"])
    full = games.row_from_match(m, m.find_player("adv1ce", "LFT").puuid, None)
    full.update(own_tier=tier_id("Gold 2"), opp_tier=tier_id("Gold 2"))
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "2026-12-10T18:00:00+00:00",
                                                      "puuid": "", "games": {full["match_id"]: full}})
    assert "Lobby</span> Gold 2" in c.get("/").data.decode()
