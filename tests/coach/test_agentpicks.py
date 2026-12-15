"""5.110: agent & map suggestions."""
from nexus.stats import agentpicks, power


def row(m, agent, won, pts, peer=50):
    """A ranked game: your points `pts` against nine players of `peer` points (power.rating: 500 + 20 * diff)."""
    lo, hi = power.LOW, power.HIGH
    return {"queue": "competitive", "map": m, "agent": agent, "won": 1.0 if won else 0.0,
            "power": {"score": lo + (hi - lo) * pts / 100, "rounds": 20}, "peers": [[15] + [0] * 9 + [peer]] * 9}


def test_switch_when_another_agent_is_clearly_better_there():
    rows = ([row("Bind", "Jett", i % 3 == 0, 45) for i in range(8)]           # most played, below the lobby
            + [row("Bind", "Raze", True, 60) for _ in range(4)]                # fewer, clearly better
            + [row("Ascent", "Jett", True, 58) for _ in range(6)])
    s = agentpicks.suggestions(rows)
    bind = next(m for m in s["maps"] if m["map"] == "Bind")
    assert bind["best"]["agent"] == "Raze" and bind["most"]["agent"] == "Jett"
    assert bind["switch"]["to"] == "Raze" and bind["switch"]["gain"] >= agentpicks.SWITCH_GAP
    assert any(line.startswith("Bind: play Raze more") for line in s["lines"])
    ascent = next(m for m in s["maps"] if m["map"] == "Ascent")
    assert ascent["switch"] is None and ascent["best"]["agent"] == "Jett"
    assert s["top"][0]["agent"] in ("Raze", "Jett") and s["maps"][0]["map"] == "Bind"       # most games first


def test_few_games_on_a_map_suggest_strong_agents_the_meta_picks_there():
    rows = [row("Bind", "Omen", True, 62) for _ in range(6)] + [row("Bind", "Sova", True, 52) for _ in range(6)]
    rows += [row("Lotus", "Sova", False, 50)]
    meta = {"Lotus": {"agents": [{"agent": "Omen", "share": 0.4}, {"agent": "Killjoy", "share": 0.5}]}}
    lotus = next(m for m in agentpicks.suggestions(rows, meta)["maps"] if m["map"] == "Lotus")
    assert lotus["try"] == ["Omen"] and lotus["best"] is None


def test_a_couple_of_games_dont_decide_and_unranked_is_left_out():
    rows = [row("Bind", "Jett", False, 45) for _ in range(6)] + [row("Bind", "Neon", True, 90) for _ in range(2)]
    rows += [dict(row("Bind", "Yoru", True, 99), queue="unrated") for _ in range(5)]
    bind = agentpicks.suggestions(rows)["maps"][0]
    assert bind["best"]["agent"] == "Jett" and bind["switch"] is None               # Neon: 2 games only
    assert all(a["agent"] != "Yoru" for a in bind["agents"])
    assert agentpicks.suggestions([]) == {"maps": [], "top": [], "lines": [], "base": power.RATING_MID}
