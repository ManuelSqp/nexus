"""5.148.0: a page per teammate (stats/teammate.py): how to play with him, you two, what to practise, his own words."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import setup_admin  # noqa: E402

from nexus import demo  # noqa: E402
from nexus.i18n import tr  # noqa: E402
from nexus.stats import teammate as tm  # noqa: E402

H = {"Origin": "http://localhost"}


def _row(**kw):
    r = {"source": "full", "v": 5, "rounds": 24, "deaths": 15, "traded_deaths": 1, "fk": 5, "fd": 1, "trade_kills": 5, "op_rounds": 6,
         "first_in": {"attack": 6}, "sides": {"attack": [12, 6], "defense": [12, 6]}, "iso": {"attack": [0, 0, 8, 5], "defense": [0, 0, 7, 3]},
         "def_zones": ["A"] * 9 + ["B"] * 2}
    return {**r, **kw}


def _match(near=5.0, trade=True):
    """You (a) and him (b) against x: in round 1 he dies near you, in round 2 you die near him; one round each."""
    def rnd(n, victim, other):
        ks = [NS(t_round_ms=1000, killer="x", victim=victim, victim_team="R", killer_team="B", victim_x=0, victim_y=0,
                 player_locations=[NS(puuid=other, x=near * 100, y=0)])]
        if trade:
            ks.append(NS(t_round_ms=3000, killer=other, victim="x", victim_team="B", killer_team="R", victim_x=0, victim_y=0, player_locations=[]))
        return NS(number=n, kills=ks)
    team = {"a": "R", "b": "R", "x": "B"}
    return NS(players={"a": NS(agent="Jett"), "b": NS(agent="Sova"), "x": NS(agent="Omen")}, team_of=team.get, other_team=lambda t: "B",
              team_rounds_won={"R": 13, "B": 7}, map_name="Haven", rounds=[rnd(1, "b", "a"), rnd(2, "a", "b")])


def test_how_to_play_with_him_and_its_german():
    ls = tm.play_with([_row() for _ in range(6)])
    text = " ".join(ls)
    for part in ("first one in on attack in 50%", "He wins 83%", "53% of his deaths are far", "Only 7% of his deaths get traded", "He trades a lot (5.0",
                 "Operator in 25%", "he's on A in 82%"):
        assert part in text, part
    assert all(x.n > 0 and tr(str(x), "de") != x for x in ls), [x for x in ls if tr(str(x), "de") == x]
    assert tm.play_with([_row()]) == []
    quiet = tm.play_with([_row(first_in={"attack": 0}, fk=2, fd=4, iso={"attack": [0, 0, 8, 0], "defense": [0, 0, 7, 1]}, op_rounds=0)] * 6)
    assert any("rarely the first" in x for x in quiet) and any("wins only 33%" in x for x in quiet) and any("stays close" in x for x in quiet)


def test_you_two(tmp_path):
    x = tm.of_match(_match(), "a", "b")
    assert x["won"] == 1 and x["for_him"] == [[1, 1, 1]] and x["for_you"] == [[2, 1, 1]] and x["agents"] == ["Jett", "Sova"]
    assert tm.of_match(_match(near=30), "a", "b")["for_him"] == [] and tm.of_match(_match(), "a", "x") is None
    (tmp_path / "matches").mkdir()
    ids = [f"m{i}" for i in range(12)]
    for i in ids:
        (tmp_path / "matches" / f"{i}.json").write_text("{}")
    tg = tm.together(ids + ["gone"], tmp_path, "a", "b", lambda f: _match(trade=False))
    assert tg["matches"] == 12 and tg["share"] == 1.0 and tg["you_trade"]["share"] == 0 and tg["you_trade"]["refs"][0] == ("m0", 1, "Haven")
    assert len(tg["lines"]) == 2 and all(tr(str(x), "de") != x for x in tg["lines"]) and tg["agents"][0]["key"] == ("Jett", "Sova")
    p = tm.practise({"key": "isolated", "title": "T", "do": "D"}, {"problems": [{"key": "alone", "drill": "x"}, ]}, tg)
    assert [y["what"] for y in p] == ["T", "You two: trades"]                      # the same habit isn't named twice


def test_the_page_and_his_own_words(app):
    c = setup_admin(app)
    ext = app.extensions["nexus"]
    store = ext["store"]
    tid = demo.create(store, ext["stats"], store.user_by_name("manuel").id, seed=1)
    pid = store.team(tid).member_list[0]["pid"]
    assert f"/teams/{tid}/player/{pid}" in c.get(f"/teams/{tid}/overview").get_data(as_text=True)
    url = f"/teams/{tid}/player/{pid}"
    page = c.get(url).get_data(as_text=True)
    assert "How to play with him" in page and "first one in on attack" in page and 'id="two"' in page
    assert c.post(url, data={"text": "Call my <flashes>"}, headers=H).status_code == 302
    assert "Call my &lt;flashes&gt;" in c.get(url).get_data(as_text=True)
    c.post(url, data={"text": ""}, headers=H)
    assert "In his own words" not in c.get(url).get_data(as_text=True)
    assert c.get(f"/teams/{tid}/player/99999").status_code == 404
