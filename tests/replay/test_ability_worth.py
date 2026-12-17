"""5.130: what each ability cast led to, from the replay's casts."""
import json
from types import SimpleNamespace as NS

from nexus import replayfile
from nexus.stats import replaystats as rs


def _match():
    kill = lambda killer, victim, t: NS(killer=killer, victim=victim, t_round_ms=int(t * 1000))   # noqa: E731
    r0 = NS(index=0, kills=[kill("mate", "e1", 12.0), kill("e2", "me", 31.0)])
    r1 = NS(index=1, kills=[kill("me", "e1", 5.5)])
    players = {"me": NS(agent="Breach"), "mate": NS(agent="Jett"), "e1": NS(agent="Omen"), "e2": NS(agent="Sova")}
    return NS(players=players, rounds=[r0, r1], team_of=lambda p: "A" if p in ("me", "mate") else "B")


def test_slots_and_what_casts_led_to():
    m = _match()
    data = {"rounds": [[0, 0], [1, 170_000]],                       # buy phases start; rounds go live at the offsets
            "casts": [[5_000, "ME", 4], [19_000, "ME", 4], [38_000, "me", 5], [199_000, "me", 3], [203_000, "me", 9], [1, "me", 7]]}
    slots = replayfile.round_cast_slots(data, m, {0: 10_000, 1: 200_000})
    assert slots[0]["me"] == [(-5.0, "Q"), (9.0, "Q"), (28.0, "E")] and slots[1]["me"] == [(-1.0, "C"), (3.0, "X")]
    ab = rs.abilities(m, slots)["me"]
    assert ab["agent"] == "Breach"
    assert ab["keys"]["Q"] == [1, 1, 0]                  # the buy-phase Q doesn't count; the other led to mate's kill
    assert ab["keys"]["E"] == [1, 0, 1]                  # E at 28 s, then died at 31 s without a kill
    assert ab["keys"]["X"] == [1, 1, 0] and "C" not in ab["keys"]


def test_pool_and_your_numbers(tmp_path):
    rdir = tmp_path
    def metrics(mid, players):
        (rdir / f"{mid}.metrics.json").write_text(json.dumps({"v": rs.VERSION, "ok": True, "players": players}))
    metrics("m1", {"me": {"abil": {"agent": "Breach", "keys": {"Q": [10, 2, 3]}}},
                   "x": {"abil": {"agent": "Breach", "keys": {"Q": [20, 8, 2]}}}})
    metrics("m2", {"y": {"abil": {"agent": "Breach", "keys": {"Q": [20, 6, 2], "E": [5, 1, 0]}}}})
    pool = rs.ability_pool(rdir, exclude="me")
    assert pool[("Breach", "Q")] == {"n": 40, "follow": 14 / 40, "lost": 4 / 40} and pool[("Breach", "E")]["n"] == 5
    assert rs.ability_pool(rdir)[("Breach", "Q")]["n"] == 50
    line = rs.facts({"games": 2, "deaths": 0, "untradeable": 0, "untradeable_share": None, "retakes": 0, "retake_arrived": 0,
                     "retake_s": None, "setups": [], "util": None, "looks": None,
                     "abilities": [{"agent": "Breach", "key": "Q", "n": 10, "follow": 0.2, "lost": 0.3}]})["ability_follow_up"]
    assert "Breach Q 20% / 30% of 10" in line


def test_agent_detail_card(app, monkeypatch):
    import json as j
    from helpers import setup_admin
    from nexus import demo
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    demo.create(store, app.extensions["nexus"]["stats"], store.user_by_name("manuel").id, seed=1)
    pid = j.loads(store.get("demo"))["pids"][0]
    monkeypatch.setattr(rs, "player", lambda *a, **k: {"games": 5, "abilities": [
        {"agent": "Jett", "key": "E", "n": 40, "follow": 0.15, "lost": 0.30}, {"agent": "Jett", "key": "C", "n": 30, "follow": 0.4, "lost": 0.1}]})
    monkeypatch.setattr(rs, "ability_pool", lambda *a, **k: {("Jett", "E"): {"n": 300, "follow": 0.35, "lost": 0.15}})
    page = c.get(f"/profiles/{pid}/agents?agent=Jett").data.decode()
    card = page[page.index("What it led to"):page.index("What it led to") + 2500]
    assert "<kbd>C</kbd>" in card and card.index("<kbd>C</kbd>") < card.index("<kbd>E</kbd>")
    assert 'class="down">15%' in card and "others 35%" in card and "From 5 games" in card
