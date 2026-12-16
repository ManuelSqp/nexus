"""5.118: where winners stand."""
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin

from nexus.stats import heatmaps as hm


def test_counts_and_view():
    ps = {"me": NS(team="A", tier="Diamond 2"), "e1": NS(team="B", tier="Diamond 1")}
    rnd = NS(index=0, winning_team="A", side_of=lambda t: "attack" if t == "A" else "defense")
    m = NS(map_name="Bind", players=ps, rounds=[rnd])
    paths = {0: {"me": [(10.0, 0.0, 0.0), (30.2, 50.0, 50.0)], "e1": [(29.5, 90.0, 10.0)]}}
    acc = {}
    hm.add_match(acc, m, paths, lambda x, y: (x / 100, y / 100))
    v = hm.view({"counts": acc, "ids": ["m1"]}, "Bind", "attack", 30, hm.nearby("Diamond"), "me")
    assert v["n_won"] == 1 and v["n_lost"] == 0 and v["n_mine"] == 1 and v["replays"] == 1
    assert v["won"][0][:2] == [20 / hm.GRID, 20 / hm.GRID] and v["won"][0][3] == 1.0
    d = hm.view({"counts": acc}, "Bind", "defense", 30, hm.nearby("Diamond"))
    assert d["n_lost"] == 1 and d["n_won"] == 0
    assert hm.view({"counts": acc}, "Bind", "attack", 30, hm.nearby("Iron"))["n_won"] == 0   # other ranks
    assert hm.rank_group("Ascendant 3") == "Ascendant" and hm.nearby("Iron") == {"Iron", "Bronze"}
    assert hm.cell(1.0, 0.5) is None


def test_page(app):
    c = setup_admin(app)
    pid = add_profile(c)
    assert "No replays counted yet" in c.get(f"/profiles/{pid}/heatmaps").data.decode()
    from nexus.stats import heatmaps as h
    cache = app.extensions["nexus"]["store"].data_dir / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / h.FILE).write_text('{"v": 1, "counts": {"Bind|attack|30|w|Diamond": {"5": 3}}, "ids": ["x"]}')
    page = c.get(f"/profiles/{pid}/heatmaps?map=Bind&rank=Diamond").data.decode()
    assert "Rounds won" in page and "3 positions" in page and "<rect" in page
