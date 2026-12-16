"""5.124: caught looking away, from the direction everyone faces in the replay."""
from types import SimpleNamespace as NS

from nexus.stats import replaystats as rs


def _match(kills):
    r = NS(index=0, kills=kills, plant=None, winning_team="T", side_of=lambda team: "attack" if team == "T" else "defense")
    return NS(players={"me": 0, "mate": 0, "k1": 0, "k2": 0}, rounds=[r], team_of=lambda p: "T" if p in ("me", "mate") else "U")


def _data(pos):
    """Positions [t, x, y, z, yaw] every 100 ms around the kills; yaw 0 = +x, 90 = +y."""
    return {"pos": {p: [[t, x, y, 0.0, yaw] for t in range(0, 6000, 100)] for p, (x, y, yaw) in pos.items()}}


def test_looking_away_vs_facing_vs_ability():
    kill = lambda killer, victim, t: NS(killer=killer, victim=victim, t_round_ms=t)          # noqa: E731
    # me at (0,0) looking +x; k1 at (0, 1000) (straight "up" = 90°) aims at me (yaw 270): me caught looking away
    # mate at (0,0) looking +y at k2 (0, 2000), who aims back: a fair duel
    # k2 also kills "me" later? no: one more kill where the killer isn't aiming (an ability): skipped
    m = _match([kill("k1", "me", 2000), kill("k2", "mate", 3000), kill("k1", "mate", 4000)])
    data = _data({"me": (0, 0, 0), "mate": (0, 0, 90), "k1": (0, 1000, 180), "k2": (0, 2000, 270)})
    data["pos"]["k1"] = [[t, 0, 1000, 0.0, 270.0 if t < 3000 else 0.0] for t in range(0, 6000, 100)]
    out = rs.looks(m, data, {0: 0}, None)
    assert out["me"] == [["attack", "", "", "", 90, 1]]                       # k1 was 90° off: caught
    assert out["mate"] == [["attack", "", "", "", 0, 0]]                      # faced k2; the k1 kill wasn't aimed
    assert rs._turn(350, 10) == 20 and rs._turn(10, 350) == 20 and round(rs._bearing((0, 0), (0, 5))) == 90


def test_callouts_and_the_coach_line():
    kill = lambda killer, victim, t: NS(killer=killer, victim=victim, t_round_ms=t)          # noqa: E731
    m = _match([kill("k1", "me", 2000)])
    data = _data({"me": (0, 0, 0), "mate": (5000, 5000, 0), "k1": (0, 1000, 270), "k2": (9000, 9000, 0)})
    mi = NS(area=lambda x, y: "Hookah" if y >= 500 else ("Short" if x >= 500 else "B Site"))
    assert rs.looks(m, data, {0: 0}, mi)["me"] == [["attack", "B Site", "Hookah", "Short", 90, 1]]
    p = {"games": 3, "deaths": 10, "untradeable": 2, "untradeable_share": 0.2, "retakes": 0, "retake_arrived": 0,
         "retake_s": None, "setups": [], "util": None,
         "looks": {"fights": 9, "caught": 3, "share": 1 / 3,
                   "angles": [{"map": "Bind", "side": "defense", "where": "B Site", "from": "Hookah", "n": 2,
                               "watching": "Short", "off": 95}]}}
    line = rs.facts(p)["caught_looking_away"]
    assert "3 of 9 gunfight deaths" in line and "Bind defense, at B Site killed from Hookah while watching Short (2x)" in line


def test_deaths_page_card(app, monkeypatch):
    import json
    from helpers import setup_admin
    from nexus import demo
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    demo.create(store, app.extensions["nexus"]["stats"], store.user_by_name("manuel").id, seed=1)
    pid = json.loads(store.get("demo"))["pids"][0]
    assert "Caught looking away" not in c.get(f"/profiles/{pid}/deaths").data.decode()     # no replay files
    monkeypatch.setattr(rs, "player", lambda *a, **k: {"games": 4, "looks": {
        "fights": 20, "caught": 5, "share": 0.25,
        "angles": [{"map": "Bind", "side": "defense", "where": "B Site", "from": "Hookah", "n": 3, "watching": "Short", "off": 100},
                   {"map": "Ascent", "side": "attack", "where": "Mid", "from": "Catwalk", "n": 1, "watching": "", "off": 80}]}})
    page = c.get(f"/profiles/{pid}/deaths").data.decode()
    card = page[page.index('id="looks"'):page.index("</section>", page.index('id="looks"'))]
    assert "25 %" in card and "From 4 games" in card and "Hookah" in card and "Catwalk" not in card   # only repeated angles
