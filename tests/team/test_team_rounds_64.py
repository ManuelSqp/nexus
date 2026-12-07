"""5.64: Team › Rounds: retakes by who's alive, post-plant spots, how fast you trade, overtime, leads you threw."""
from types import SimpleNamespace as NS

from helpers import setup_admin
from test_discord_bot import _setup

from nexus.stats import teamrounds as trd

US, THEM = "Blue", "Red"
P_US, P_THEM = ["u1", "u2", "u3", "u4", "u5"], ["e1", "e2", "e3", "e4", "e5"]


def kill(t, killer, victim):
    return NS(t_round_ms=int(t * 1000), killer=killer, killer_team=US if killer in P_US else THEM,
              victim=victim, victim_team=US if victim in P_US else THEM)


def rnd(n, won, side="defense", plant=None, kills=(), loadout=4000):
    stats = {p: NS(team=US, loadout_value=loadout) for p in P_US}
    return NS(number=n, winning_team=US if won else THEM, plant=plant, kills=list(kills), stats=stats,
              side_of=lambda team, s=side: s if team == US else ("attack" if s == "defense" else "defense"))


def match(rounds, map_name="Ascent"):
    players = {**{p: NS(team=US) for p in P_US}, **{p: NS(team=THEM) for p in P_THEM}}
    return NS(rounds=rounds, players=players, map_name=map_name, map_id="m", started_at="2026-12-01T19:00:00+00:00")


def test_retakes_and_trades():
    plant_b = NS(t_round_ms=40000, site="B", team=THEM, player_locations=[])
    rounds = [rnd(1, True, plant=plant_b, kills=[kill(10, "e1", "u1"), kill(11, "u2", "e1")]),       # 4v4 at the plant, won
              rnd(2, False, plant=plant_b, kills=[kill(10, "e1", "u1"), kill(20, "e2", "u2")]),      # 3v5, lost
              rnd(3, False, plant=NS(t_round_ms=30000, site="A", team=THEM, player_locations=[]))]   # 5v5, lost
    r = trd.retakes([(match(rounds), US)])
    assert r["rounds"] == 3 and r["won"] == 1 and {s["site"]: s["rounds"] for s in r["sites"]} == {"A": 1, "B": 2}
    assert [o["label"] for o in r["odds"]] == ["5v5", "4v4", "3v5"]
    t = trd.trades([(match(rounds), US)])
    assert t["deaths"] == 3 and t["traded"] == 1 and t["traded_3s"] == 1 and t["never"] == 2 and t["bins"][1]["n"] == 1


def test_postplants():
    loc = lambda p, x: NS(puuid=p, team=US if p in P_US else THEM, x=x, y=0)          # noqa: E731
    plant = lambda: NS(t_round_ms=40000, site="A", team=US, player_locations=[loc("u1", 1), loc("u2", 2), loc("e1", 9)])  # noqa: E731
    rounds = [rnd(1, True, "attack", plant()), rnd(2, False, "attack", plant()), rnd(3, True, "attack", plant())]
    pp = trd.postplants([(match(rounds), US)], lambda m, x, y: {1: "A Site", 2: "A Main", 9: "Heaven"}[x])
    assert pp[0]["rounds"] == 3 and pp[0]["won"] == 2
    assert {s["area"]: (s["won"], s["lost"]) for s in pp[0]["spots"]} == {"A Site": (2, 1), "A Main": (2, 1)}


def test_leads_and_overtime():
    # 11–2 up, then lost 11–13 after dying first every round
    rs = [rnd(i + 1, i not in (3, 7), kills=[kill(5, "u1", "e1")]) for i in range(10)]
    rs += [rnd(11 + i, i < 3, kills=[kill(5, "u1", "e1")] if i < 3 else [kill(5, "e1", "u1")]) for i in range(14)]
    m = match(rs)
    sl = trd._score_line(m, US)
    assert sl[12] == (11, 2) and sl[-1] == (11, 13)
    ld = trd.leads([(m, US)])
    assert ld["leads"] == 1 and len(ld["thrown"]) == 1 and ld["thrown"][0]["lead"] == "11–2"
    assert ld["thrown"][0]["after"]["first_death_pct"] == 100
    assert any("died first" in c for c in ld["thrown"][0]["changes"]) and ld["comebacks"] == []
    ot = trd.overtime([(m, US)])
    assert ot["matches"] == 0
    ot_rounds = [rnd(i + 1, i % 2 == 0) for i in range(24)] + [rnd(25, True, "attack"), rnd(26, True, "defense")]
    ot = trd.overtime([(match(ot_rounds), US)])
    assert ot["matches"] == 1 and ot["won"] == 1 and ot["rounds_won"] == 2 and ot["attack"] == [1, 1]


def test_rounds_page(app, monkeypatch):
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    page = c.get(f"/teams/{tid}/rounds").data.decode()
    assert "Retakes" in page and "How fast you trade" in page and "Leads you threw" in page and "Overtime" in page
    assert f"/teams/{tid}/rounds" in c.get(f"/teams/{tid}/premier").data.decode()
