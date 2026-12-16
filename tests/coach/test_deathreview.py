"""5.115: why you died, across your games."""
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin

from nexus.pipeline import load_match_from_file
from nexus.stats import deathreview as dr
from nexus.stats import games


def L(pu, team, x, y):
    return NS(puuid=pu, team=team, x=x, y=y)


def test_isolated_traded_and_where():
    ps = {p: NS(puuid=p, team=t) for p, t in (("me", "A"), ("m2", "A"), ("e1", "B"), ("e2", "B"))}
    k1 = NS(t_round_ms=1000, killer="e1", killer_team="B", victim="me", victim_team="A", victim_x=0, victim_y=0, weapon="Vandal",
            player_locations=[L("m2", "A", 3000, 0), L("e1", "B", 500, 0)])                    # mate 30 m away: alone
    k2 = NS(t_round_ms=2500, killer="m2", killer_team="A", victim="e1", victim_team="B", victim_x=0, victim_y=0, weapon="",
            player_locations=[])                                                               # traded 1.5 s later
    k3 = NS(t_round_ms=1000, killer="e2", killer_team="B", victim="me", victim_team="A", victim_x=0, victim_y=0, weapon="Sheriff",
            player_locations=[L("m2", "A", 500, 0)])                                          # mate 5 m away
    R = lambda ks: NS(index=0, kills=ks, winning_team="B", attacking_team="A", plant=None,    # noqa: E731
                      side_of=lambda t: "attack" if t == "A" else "defense")
    m = NS(players=ps, teams=["A", "B"], rounds=[R([k1, k2]), R([k3])], players_on=lambda t: [p for p in ps.values() if p.team == t])
    d = dr.deaths(m, "me", callout=lambda x, y: "B Site")
    assert d[0]["isolated"] and d[0]["near"] == 30.0 and d[0]["traded"] and d[0]["where"] == "B Site" and d[0]["cost"] > 0
    assert not d[1]["isolated"] and d[1]["near"] == 5.0 and not d[1]["traded"]


def test_review_and_page(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    row = dict(games.row_from_match(m, me.puuid, None), queue="competitive")
    sr = app.extensions["nexus"]["stats"]
    sr.games(pid).save({"version": 1, "updated": "", "puuid": me.puuid, "games": {row["match_id"]: row}})
    d = dr.review([row], app.extensions["nexus"]["store"].data_dir / "cache", me.puuid, load_match_from_file)
    assert d["n"] == me.deaths and d["matches"] == 1 and d["items"] == sorted(d["items"], key=lambda x: -x["cost"])
    page = c.get(f"/profiles/{pid}/deaths").data.decode()
    assert "Alone when you died" in page and "The costliest deaths" in page
