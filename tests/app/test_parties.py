"""Who queued together (stats/games.py: parties), on the match history and on Stats & maps."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, setup_admin  # noqa: E402

from nexus.pipeline import load_match_from_file  # noqa: E402
from nexus.stats import aggregate, games  # noqa: E402


def match(ours, theirs):
    """ours / theirs: party ids per player ("" = no party id)."""
    ps = {f"r{i}": NS(puuid=f"r{i}", team="Red", party_id=pid) for i, pid in enumerate(ours)}
    ps |= {f"b{i}": NS(puuid=f"b{i}", team="Blue", party_id=pid) for i, pid in enumerate(theirs)}
    return NS(players=ps)


def test_parties():
    m = match(["A", "A", "B", "B", "C"], ["X"] * 5)
    assert games.parties(m, "r0", "Red") == {"party": 2, "our_stacks": [2, 2, 1], "opp_stacks": [5]}
    assert games.parties(match(["A", "", "", "", ""], ["X", "Y", "Z", "", ""]), "r1", "Red")["party"] == 1
    assert games.parties(match(["A", "A", "A", "A", "A"], list("VWXYZ")), "r4", "Red")["our_stacks"] == [5]
    assert [games.stacks_text(s) for s in ([5], [2, 2, 1], [1] * 5, [3, 1, 1], [])] == \
        ["5-stack", "2+2+1", "all solo", "3+1+1", ""]
    assert [games.party_name(n) for n in (1, 2, 3, 4, 5)] == ["Solo", "Duo", "Trio", "4-stack", "5-stack"]


def test_by_party():
    def row(party, won, opp=(1, 1, 1, 1, 1)):
        return {"party": party, "won": won, "rounds": 20, "acs": 200, "kills": 15, "deaths": 15, "assists": 5,
                "opp_stacks": list(opp), "queue": "competitive"}
    rows = [row(1, True), row(1, False), row(5, True, (5,)), row(5, False, (5,)), row(5, True), {"rounds": 20}]
    out = {p["party"]: p for p in aggregate.by_party(rows)}
    assert set(out) == {1, 5} and out[1]["games"] == 2 and out[1]["vs5"] is None
    assert out[5]["games"] == 3 and out[5]["vs5"]["games"] == 2 and out[5]["vs5"]["wr"] == 0.5


def test_pages_show_it(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    m = load_match_from_file(synthetic["match"])
    full = games.row_from_match(m, m.find_player("adv1ce", "LFT").puuid, None)
    assert {"party", "our_stacks", "opp_stacks"} <= set(full) and full["v"] == 14
    full.update(party=2, our_stacks=[2, 2, 1], opp_stacks=[5], queue="competitive")
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "2026-12-10T18:00:00+00:00",
                                                      "puuid": "", "games": {full["match_id"]: full}})
    home = c.get("/").data.decode()
    assert "Duo vs" not in home                       # 5.105: the row no longer names the parties (the scoreboard marks them)
    stats = c.get(f"/profiles/{pid}/stats").data.decode()
    assert 'id="parties"' in stats and "<td>Duo</td>" in stats
