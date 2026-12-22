"""5.144.0: one focus for the next match, checked after it, and the record (stats/nextfocus.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, setup_admin  # noqa: E402

from nexus.stats import nextfocus as nf  # noqa: E402


def _m(i, alone=0, first=0, wins=(), rounds=24, deaths=12):
    """Match i (day i): dies in rounds 1..deaths, alone in the first ones, first in the last ones; won rounds: wins."""
    x = lambda n: [n, int(n in wins)]  # noqa: E731
    died = [x(n) for n in range(1, deaths + 1)]
    return {"id": f"m{i}", "at": 1000.0 * i, "map": "Haven", "rounds": rounds, "died": died, "isolated": died[:alone],
            "untraded": [], "opening": died[deaths - first:] if first else [], "ahead": []}


BASE = [_m(i, alone=6, first=3, wins=range(7, 13)) for i in range(10, 0, -1)]      # newest first; alone: always lost


def test_the_costliest_habit_is_the_focus(tmp_path):
    c = nf.costs(BASE)
    assert c[0]["key"] == "isolated" and c[0]["per"] == 6.0 and c[0]["cost"] > 4 and c[1]["cost"] == 0
    d = nf.update(nf.Store(tmp_path / "f.json"), BASE)
    assert d["now"]["key"] == "isolated" and d["log"] == []                       # the matches before it don't count
    v = nf.view(d)
    assert v["now"]["target"] == 4 and v["last"] is None and v["past"] == []
    assert nf.update(nf.Store(tmp_path / "g.json"), BASE[:3])["now"] is None      # too few rounds
    assert nf.update(nf.Store(tmp_path / "h.json"), BASE, report_focus="opening")["now"]["by"] == "report"


def test_kept_twice_moves_on_and_the_record_stays(tmp_path):
    st = nf.Store(tmp_path / "f.json")
    nf.update(st, BASE)
    ms = [_m(11, alone=7)] + BASE
    d = nf.update(st, ms)
    assert [(x["kept"], x["hits"][:2]) for x in d["log"]] == [(False, [1, 2])]
    assert nf.view(d)["last"]["refs"][0] == ("m11", 1, "Haven") and nf.view(d)["last"]["n"] == 7
    ms = [_m(13, alone=2, first=3), _m(12, alone=1, first=3)] + ms
    d = nf.update(st, ms)
    assert [x["kept"] for x in d["log"]] == [False, True, True] and d["now"]["key"] == "opening" and d["now"]["at"] == 13000.0
    assert nf.update(st, ms) == d                                                 # nothing twice
    p = nf.view(d)["past"][0]
    assert (p["key"], p["matches"], p["kept"], p["before"], p["during"], p["change"], p["open"]) == ("isolated", 3, 2, 6.0, 3.3, "better", False)


def test_missed_four_times_gives_another_one_and_you_can_pick(tmp_path):
    st = nf.Store(tmp_path / "f.json")
    nf.update(st, BASE)
    ms = [_m(i, alone=6, first=3, wins=range(7, 13)) for i in range(14, 10, -1)] + BASE
    d = nf.update(st, ms)
    assert not any(x["kept"] for x in d["log"]) and len(d["log"]) == 4 and d["now"]["key"] == "opening"
    assert nf.choose(st, ms, "isolated", now=20000.0) and st.load()["now"]["by"] == "you"
    assert not nf.choose(st, ms, "untraded") and not nf.choose(st, ms, "nope")
    assert nf.allowed(1.0, 24) == 1 and nf.allowed(6.0, 13) == 2


def test_pages_and_the_real_match(app):
    c = setup_admin(app)
    pid = add_profile(c)
    from helpers import MATCH_ID
    from nexus.pipeline import load_match_from_file
    ext = app.extensions["nexus"]
    f = ext["store"].data_dir / "cache" / "matches" / f"{MATCH_ID}.json"
    m = load_match_from_file(f)
    me = m.find_player("adv1ce", "LFT")
    x = nf.of_match(m, me.puuid)
    assert x["rounds"] == len(m.rounds) and len(x["died"]) == me.deaths and all(r in x["died"] for k in nf.FOCUS for r in x[k])
    assert "Your focus for the next match" in c.get(f"/profiles/{pid}/experiments").get_data(as_text=True)
    nf.Store(ext["stats"].focus_store(pid).path).save(nf.update(nf.Store(ext["stats"].focus_store(pid).path), BASE))
    home = c.get("/").get_data(as_text=True)
    assert "Next match:" in home and "Don&#39;t die alone" in home
    assert "next-focus" in c.get(f"/profiles/{pid}/today").get_data(as_text=True)
    assert c.post(f"/profiles/{pid}/experiments", data={"focus": "opening"}, headers={"Origin": "http://localhost"}).status_code == 302
