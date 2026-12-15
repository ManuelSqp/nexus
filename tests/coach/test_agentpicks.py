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


def test_rank_forecast():
    from nexus.stats import rank as rk

    def pts(seq, changes=None):
        out = []
        for i, (tier, rr) in enumerate(seq):
            out.append({"date": f"2026-12-{i + 1:02d}", "tier": tier, "rr": rr, "pts": rk.points(tier, rr),
                        "name": rk.tier_name(tier), "change": (changes or [None] * len(seq))[i]})
        return out
    up = pts([(20, 10 + 8 * i) for i in range(11)])                       # +8 RR a game, now at 90
    f = rk.forecast(up)
    assert f["trend"] == "up" and f["per_game"] == 8.0 and f["to"] == rk.tier_name(21) and f["in_games"] == 2
    down = pts([(20, 60 - 5 * i) for i in range(11)])                     # -5 a game, now at 10
    f = rk.forecast(down)
    assert f["trend"] == "down" and f["to"] == rk.tier_name(19) and f["in_games"] == 3
    flat = pts([(20, 50)] * 8, [None] + [20, -18, 21, -17, 20, -19, 22])
    f = rk.forecast(flat)
    assert f["trend"] == "flat" and f["to"] is None and f["win_rr"] == 21 and f["loss_rr"] == 18 and f["need"] == 46
    assert rk.forecast(up[:5]) is None
    imm = pts([(24, 10 * i) for i in range(8)])                            # Immortal: leaderboard, no "next rank"
    assert rk.forecast(imm)["to"] is None and rk.forecast(imm)["trend"] == "up"
