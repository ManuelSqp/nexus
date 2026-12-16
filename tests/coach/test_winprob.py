"""5.114: win chance per moment, and the impact of kills, plants and deaths."""
from types import SimpleNamespace as NS

from nexus.pipeline import load_match_from_file
from nexus.stats import winprob as wp


def test_formula_is_sensible():
    assert wp.chance("attack", 5, 5, False) < 0.5 < wp.chance("defense", 5, 5, False)
    assert wp.chance("attack", 4, 5, False) < wp.chance("attack", 5, 5, False) < wp.chance("attack", 5, 4, False)
    assert wp.chance("attack", 3, 3, True) > wp.chance("attack", 3, 3, False)            # the spike helps the attack
    assert wp.chance("attack", 0, 3, False) == 0.0 and wp.chance("defense", 2, 0, False) == 1.0
    assert 0 < wp.chance("attack", 0, 2, True) < 0.5 and 0.5 < wp.chance("defense", 1, 0, True) < 1


def test_learned_counts_steady_toward_the_formula():
    t = {"counts": {wp.key("attack", 2, 2, True): [200, 180]}}
    p = wp.chance("attack", 2, 2, True, t)
    assert 0.85 < p < 0.9                                                     # 180/200 seen, a little pulled
    few = {"counts": {wp.key("attack", 2, 2, True): [2, 0]}}
    assert wp.chance("attack", 2, 2, True, few) > 0.5                           # 2 losses don't decide


def test_learn_moments_and_impact(synthetic, tmp_path):
    m = load_match_from_file(synthetic["match"])
    (tmp_path / "matches").mkdir()
    (tmp_path / "matches" / f"{m.match_id}.json").write_bytes(open(synthetic["match"], "rb").read())
    t = wp.learn(tmp_path, load_match_from_file)
    assert t["ids"] == [m.match_id] and wp.rounds_learned(t) == len(m.rounds)
    assert wp.learn(tmp_path, load_match_from_file, t)["counts"] == t["counts"]   # not counted twice
    ms = wp.moments(m, t)
    kills = [x for x in ms if x["kind"] == "kill"]
    assert len(kills) == sum(len(r.kills) for r in m.rounds)
    assert all(x["delta"] >= -1e-9 for x in kills if x["actor"])                   # a kill never hurts the killer's team
    imp = wp.impact(m, t)
    assert set(imp) == set(m.players) and all(-len(m.rounds) <= v <= len(m.rounds) for v in imp.values())
    me = m.find_player("adv1ce", "LFT")
    deaths = wp.death_costs(m, me.puuid, t)
    assert deaths == sorted(deaths, key=lambda d: -d["cost"]) and all(d["target"] == me.puuid for d in deaths)
    assert all(x["actor"] == me.puuid for x in wp.plays(m, me.puuid, t))


def test_refresh_stores_and_reuses(synthetic, tmp_path, monkeypatch):
    monkeypatch.setattr(wp, "_table", None)
    (tmp_path / "matches").mkdir()
    (tmp_path / "matches" / "x.json").write_bytes(open(synthetic["match"], "rb").read())
    t = wp.refresh(tmp_path, load_match_from_file)
    assert (tmp_path / wp.FILE).is_file() and wp.table(tmp_path) is t
    assert wp.refresh(tmp_path, load_match_from_file) is t                         # a day hasn't passed


def test_a_plant_adds_to_the_attackers_chance():
    teams = ["A", "B"]
    ps = {f"a{i}": NS(puuid=f"a{i}", team="A") for i in range(5)} | {f"b{i}": NS(puuid=f"b{i}", team="B") for i in range(5)}
    rnd = NS(index=0, winning_team="A", attacking_team="A", kills=[], side_of=lambda t: "attack" if t == "A" else "defense",
             plant=NS(t_round_ms=50000, team="A", player="a0"))
    m = NS(teams=teams, players=ps, rounds=[rnd], players_on=lambda t: [p for p in ps.values() if p.team == t])
    plant = wp.moments(m)[0]
    assert plant["kind"] == "plant" and plant["actor"] == "a0" and plant["delta"] > 0.1
