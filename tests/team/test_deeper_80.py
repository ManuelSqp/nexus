"""5.80: utility per round, positioning drift, patches, lobbies, win conditions."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin

from nexus.stats import deeper as dp


def test_utility_patches_lobbies():
    r = lambda **k: {"agent": "Sova", "rounds": 20, "won": 1, "acs": 200, **k}       # noqa: E731
    rows = [r(casts={"c": 20, "q": 10, "e": 20, "x": 2}) for _ in range(3)]
    u = dp.utility(rows)[0]
    assert u["per_round"] == {"c": 1.0, "q": 0.5, "e": 1.0, "x": 0.1} and u["total"] == 2.6
    rows = [r(patch="9.10", won=1)] * 3 + [r(patch="9.11", won=0, acs=150)] * 3
    p = dp.patches(rows)[0]["rows"]
    assert [x["patch"] for x in p] == ["9.10", "9.11"] and p[1]["win"] == 0 and p[1]["acs"] == 150
    lb = {x["key"]: x for x in dp.lobbies([r(own_tier=15, opp_tier=18, won=0), r(own_tier=15, opp_tier=15), r(own_tier=15, opp_tier=12)])}
    assert lb["stronger"]["win"] == 0 and lb["even"]["win"] == 100 and lb["weaker"]["games"] == 1


def test_drift():
    now = datetime(2026, 12, 8, tzinfo=timezone.utc)
    r = lambda days, zones: {"map": "Bind", "started_at": (now - timedelta(days=days)).isoformat(), "def_zones": zones}   # noqa: E731
    rows = [r(5, ["A"] * 6), r(40, ["B"] * 6)]
    d = dp.drift(rows, now)
    assert {x["site"]: (x["before"], x["now"]) for x in d} == {"A": (0, 100), "B": (100, 0)}


def test_win_conditions():
    k = lambda t, kt, vt, killer="k", victim="v": NS(t_round_ms=t, killer_team=kt, victim_team=vt, killer=killer, victim=victim)   # noqa: E731
    rnd = lambda kills, won, plant=None: NS(kills=kills, winning_team="Red" if won else "Blue", plant=plant, side_of=lambda t: "attack")  # noqa: E731
    rounds = [rnd([k(1000, "Red", "Blue"), k(2000, "Red", "Blue")], True, NS(team="Red", t_round_ms=30000)) for _ in range(5)] + \
             [rnd([k(1000, "Blue", "Red")], False) for _ in range(5)]
    w = {x["what"]: x["win"] for x in dp.win_conditions([(NS(rounds=rounds), "Red")])}
    assert w["You got the first kill"] == 100 and w["You died first"] == 0 and w["You planted in the first 45 s"] == 100


def test_page(app):
    a = setup_admin(app)
    pa = add_profile(a, "adv1ce", "#LFT")
    page = a.get(f"/profiles/{pa}/deeper").data.decode()
    assert "Utility per round" in page and "Stronger and weaker lobbies" in page
    assert f"/profiles/{pa}/deeper" in a.get(f"/profiles/{pa}/stats").data.decode()
