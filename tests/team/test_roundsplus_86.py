"""5.86: thrown advantages, utility timing, weapons and buys."""
from types import SimpleNamespace as NS

from nexus.stats import roundsplus as rp

US = [f"u{i}" for i in range(5)]
THEM = [f"t{i}" for i in range(5)]


def k(t, killer, victim, weapon="Vandal"):
    return NS(t_round_ms=t, killer=killer, victim=victim, weapon=weapon)


def st(casts=0, weapon="Vandal", value=4500):
    return NS(ability_casts={"c": casts}, weapon=weapon, loadout_value=value)


def rnd(i, kills, won, stats=None, plant=None):
    return NS(index=i, number=i + 1, kills=kills, winning_team="Red" if won else "Blue", plant=plant,
              side_of=lambda t: "attack", stats=stats or {p: st(1) for p in US})


def match(rounds):
    ps = [NS(puuid=p, name=p.upper(), team="Red") for p in US] + [NS(puuid=p, name=p, team="Blue") for p in THEM]
    return NS(map_name="Bind", started_at="2026-12-01", rounds=rounds, players_on=lambda t: [p for p in ps if p.team == t])


def test_thrown():
    lost = rnd(3, [k(1000, "u0", "t0"), k(2000, "u1", "t1"), k(3000, "t2", "u2"), k(9000, "t2", "u3"), k(9500, "t2", "u4"),
                   k(9900, "t2", "u0"), k(9990, "t2", "u1")], False)
    won = rnd(4, [k(1000, "u0", "t0"), k(2000, "u1", "t1")], True)
    t = rp.thrown([(match([lost, won]), "Red")])
    assert t["rounds"] == 2 and t["thrown"] == 1 and t["pct"] == 50 and t["last"][0]["best"] == "5v3" and t["last"][0]["first_after"] == "U2"


def test_utility_and_weapons():
    rounds = [rnd(i, [k(5000, "t0", "u0", "Phantom")], False, {p: st(0) for p in US}) for i in range(1, 11)]
    rounds += [rnd(0, [k(5000, "u0", "t0", "Classic")], True, {p: st(1, "Classic", 800) for p in US})]
    m = match(rounds)
    u = rp.utility_timing([(m, "Red")])
    assert u[0]["name"] == "U0" and u[0]["pct"] == 100 and u[0]["early_unused"] == 10
    w = rp.weapons([(m, "Red")])
    assert {b["kind"]: b["win"] for b in w["buys"]} == {"Pistol": 100, "Full buy": 0}
    assert w["kills"][0]["weapon"] == "Classic" and w["guns"][0] == {"weapon": "Vandal", "rounds": 10, "win": 0}
