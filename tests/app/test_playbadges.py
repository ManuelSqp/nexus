"""Profile badges (stats/playbadges.py): from the newest ranked games, against the players in the same matches."""
from nexus.stats import playbadges as pb


def game(k=20, d=14, a=6, adr=150.0, acs=230, agent="Omen", peers_acs=200, peer=(0.7, 0.7, 0.27, 135.0), n=5):
    p = [None, peers_acs, *peer[:3], peer[3], None, None, 0, 0, 50]
    return {"queue": "competitive", "rounds": 20, "kills": k, "deaths": d, "assists": a, "adr": adr, "acs": acs,
            "agent": agent, "peers": [list(p) for _ in range(n)]}


def ids(bs):
    return {b["id"]: b for b in bs}


def test_too_few_games():
    assert pb.badges([game()] * 4) == []


def test_badges_against_the_lobby():
    # lobby: everyone 0.7 kills, 0.7 deaths, 0.27 assists, 135 ADR per round; you: 1.0 / 0.7 / 0.3 / 150
    rows = [game(peers_acs=200)] * 8 + [game(peers_acs=300)] * 2
    b = ids(pb.badges(rows))
    assert b["top"]["level"] == 3 and "8 of 10 games" in b["top"]["text"]          # top of the board in 80 %
    assert b["role_controller"]["name"] == "Controller" and "100 % of games" in b["role_controller"]["text"]
    assert b["executioner"]["roman"] == "III" and "1.00" in b["executioner"]["text"]
    assert b["destroyer"]["level"] == 3 and b["collaborator"]["level"] == 3
    assert "fall_guy" not in b and "survivor" not in b                              # deaths equal the lobby's


def test_fall_guy_is_a_weakness_and_survivor_its_opposite():
    many = ids(pb.badges([game(d=20)] * 10))
    assert many["fall_guy"]["good"] is False and "1.00" in many["fall_guy"]["text"] and "survivor" not in many
    few = ids(pb.badges([game(d=8)] * 10))
    assert few["survivor"]["good"] is True and "fall_guy" not in few


def test_without_lobby_data_typical_numbers_are_the_reference():
    rows = [dict(game(k=10, a=5, adr=135.0, d=14), peers=[]) for _ in range(10)]   # 0.5 kills: below typical
    b = ids(pb.badges(rows))
    assert "executioner" not in b and "top" not in b and "role_controller" in b



def test_home_shows_the_badges(app, synthetic):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parents[1]))
    from helpers import add_profile, setup_admin
    from nexus.pipeline import load_match_from_file
    from nexus.stats import games
    c = setup_admin(app)
    pid = add_profile(c)
    m = load_match_from_file(synthetic["match"])
    full = games.row_from_match(m, m.find_player("adv1ce", "LFT").puuid, None)
    rows = {f"m{i}": dict(full, match_id=f"m{i}", started_at=f"2026-12-0{i}T20:00:00Z", queue="competitive")
            for i in range(1, 7)}
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "2026-12-10T18:00:00+00:00",
                                                      "puuid": "", "games": rows})
    page = c.get("/").data.decode()
    assert 'class="pfb-row"' in page and 'role="tooltip"' in page and "of games." in page
    assert page.count('class="pfb ') == len(pb.badges(list(rows.values())))
