"""5.65: caught looking away, what utility led to, what a scouted team does ahead and behind, and "tag" said in
voice chat."""
import math
from types import SimpleNamespace as NS

from helpers import setup_admin
from test_discord_bot import _setup
from test_team_rounds_64 import P_THEM, P_US, THEM, US, kill, match, rnd

from nexus.stats import comms as cm
from nexus.stats import scouting
from nexus.stats import teamrounds as trd


class VM:
    ok = True

    def angle_to(self, pl, x, y):
        look = pl.view
        d = abs((math.atan2(y - pl.y, x - pl.x) - look + math.pi) % (2 * math.pi) - math.pi)
        return math.degrees(d)


def test_caught():
    def k(t, killer, victim, view):
        kk = kill(t, killer, victim)
        locs = {victim: NS(puuid=victim, x=0, y=0, view=view), killer: NS(puuid=killer, x=10, y=0, view=math.pi)}
        kk.loc_of = lambda p: locs.get(p)
        return kk
    rounds = [rnd(i + 1, False, kills=[k(5, "e1", "u1", 0.0 if i < 2 else math.pi)]) for i in range(6)]   # 2 facing, 4 away
    out = trd.caught([(match(rounds), US)], {"u1": "Ka"}, lambda m, x, y: "A Main", lambda m: VM())
    assert out == [{"name": "Ka", "deaths": 6, "off": 4, "pct": 67, "where": ["A Main"]}]


def test_utility_value():
    def kk(t):
        x = kill(t, "u2", "e1")
        x.victim_x, x.victim_y = 0.0, 0.0
        return x
    rounds = [rnd(1, True, kills=[kk(12)]), rnd(2, True, kills=[kk(40)])]
    m = match(rounds)
    m.match_id = "m1"
    ex = {"m1": {"m": 10.0, "rounds": [
        {"n": 1, "util": [["smoke", "Omen", "E", 10.0, "A", "A Main", 500, 500, None, None, "", "u1"]]},      # kill 2 s later, there
        {"n": 2, "util": [["flash", "Skye", "Q", 10.0, "A", "A Main", 500, 500, None, None, "", "u1"]]}]}}    # kill 30 s later
    out = trd.utility_value(ex, {"m1": m}, {"u1"}, {"u1": "Ka"}, lambda mm, x, y: (505, 500))
    assert out[0]["name"] == "Ka" and out[0]["thrown"] == 2 and out[0]["led"] == 1 and out[0]["pct"] == 50
    assert {x["type"]: x["led"] for x in out[0]["types"]} == {"smoke": 1, "flash": 0}


def test_score_states():
    rounds = [rnd(i + 1, i < 4, "attack" if i % 2 else "defense", loadout=1000 if i >= 4 else 4000) for i in range(8)]
    st = {x["state"]: x for x in scouting.score_states([(match(rounds), US)])}
    assert st["ahead"]["rounds"] == 5 and st["ahead"]["won_pct"] == 40 and st["even"]["rounds"] == 3
    assert st["ahead"]["eco_pct"] == 60


def test_voice_tags():
    rev = {"rounds": [{"number": 3, "lines": [{"t": 12.0, "text": "tag that", "who": "Ka"}, {"t": 15.0, "text": "nice"},
                                             {"t": 20.0, "text": "Markier das bitte"}, {"t": 21, "text": "stage set"}]}]}
    assert [(x["round"], x["t"]) for x in cm.tagged(rev)] == [(3, 12.0), (3, 20.0)]


def test_rounds_page_more(app, monkeypatch):
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    page = c.get(f"/teams/{tid}/rounds").data.decode()
    assert "Caught looking away" in page and "What your utility led to" in page
    assert P_US and P_THEM and THEM
