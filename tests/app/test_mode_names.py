"""Riot's internal words for game modes never reach the page: "hurm" is Team Deathmatch."""
import pytest
from helpers import add_profile, setup_admin

from nexus.coach import gamepick
from nexus.modes import mode_name


@pytest.mark.parametrize("raw, name", [
    ("hurm", "Team Deathmatch"), ("HURM", "Team Deathmatch"), ("team deathmatch", "Team Deathmatch"), ("TeamDeathmatch", "Team Deathmatch"),
    ("spikerush", "Spike Rush"), ("ggteam", "Escalation"), ("onefa", "Replication"), ("competitive", "Competitive"),
    ("Custom Game", "Custom Game"), ("some_new_mode", "Some New Mode"), ("2v2 Skirmish", "2v2 Skirmish"), ("", ""), (None, "")])
def test_names(raw, name):
    assert mode_name(raw) == name


def test_home_and_the_coach_say_team_deathmatch(app):
    c = setup_admin(app)
    pid = add_profile(c)
    row = {"match_id": "m1", "source": "stored", "map": "District", "agent": "Jett", "queue": "hurm", "won": 1.0, "kills": 30, "deaths": 20,
           "assists": 4, "rounds": 1, "acs": 200, "adr": 150, "started_at": "2026-12-22T19:00:00Z", "score": "100-80"}
    games = app.extensions["nexus"]["stats"].games(pid)
    data = games.load()
    data["games"] = {"m1": row}
    games.save(data)
    page = c.get("/").get_data(as_text=True)
    assert "Jett · Team Deathmatch" in page and "Hurm" not in page
    assert "Team Deathmatch District" in gamepick.line(row)
