"""5.112: clutch & post-plant review, and utility per round in the scoreboard."""
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin

from nexus.pipeline import load_match_from_file
from nexus.stats import games, latereview


def K(t, killer, victim, kt, vt):
    return NS(t_round_ms=t, killer=killer, victim=victim, killer_team=kt, victim_team=vt)


def P(pu, team):
    return NS(puuid=pu, team=team)


def match(rounds):
    ps = {pu: P(pu, "A") for pu in ("me", "a2", "a3")} | {pu: P(pu, "B") for pu in ("b1", "b2", "b3")}
    return NS(players=ps, teams=["A", "B"], rounds=rounds, players_on=lambda t: [p for p in ps.values() if p.team == t])


def R(kills, winner, side="attack", plant=None):
    return NS(kills=kills, winning_team=winner, plant=plant, side_of=lambda t: side if t == "A" else "defense")


def test_situations():
    clutch = R([K(1000, "b1", "a2", "B", "A"), K(2000, "b2", "a3", "B", "A"),            # 1v3 from here
                K(3000, "me", "b1", "A", "B"), K(4000, "me", "b2", "A", "B"), K(5000, "me", "b3", "A", "B")], "A")
    plant = R([K(1000, "me", "b1", "A", "B"), K(9000, "b2", "a2", "B", "A")], "B", plant=NS(t_round_ms=5000))
    retake = R([K(8000, "b1", "me", "B", "A")], "B", side="defense", plant=NS(t_round_ms=6000))
    s = latereview.situations(match([clutch, plant, retake]), "me")
    c = next(x for x in s if x["kind"] == "clutch")
    assert c["label"] == "1v3" and c["won"] and c["kills"] == 3 and c["survived"] and c["round"] == 1
    p = next(x for x in s if x["kind"] == "postplant")
    assert p["label"] == "3v2" and p["diff"] == 1 and not p["won"] and p["round"] == 2
    r = next(x for x in s if x["kind"] == "retake")
    assert r["label"] == "3v3" and r["round"] == 3
    assert latereview.situations(match([clutch]), "nobody") == []


def test_review_and_page(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    row = games.row_from_match(m, me.puuid, None)
    row["queue"] = "competitive"
    sr = app.extensions["nexus"]["stats"]
    store = app.extensions["nexus"]["store"]
    sr.games(pid).save({"version": 1, "updated": "", "puuid": me.puuid, "games": {row["match_id"]: row}})
    d = latereview.review([row], store.data_dir / "cache", me.puuid, load_match_from_file)
    assert d["matches"] == 1 and all(x["match_id"] == row["match_id"] for x in d["items"])
    page = c.get(f"/profiles/{pid}/late-rounds").data.decode()
    assert "Clutches &amp; post-plants" in page and "Round by round" in page and f"/round/{row['match_id']}/" in page
    assert c.get(f"/profiles/{pid}/late-rounds?kind=clutch").status_code == 200
    sb = c.get(f"/profiles/{pid}/games/{row['match_id']}/scoreboard").data.decode()
    assert ">UT</th>" in sb and 'title="C ' in sb                       # utility per round from the match data
