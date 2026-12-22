"""5.151.0: what the last losses were lost on (stats/losses.py), and the practice items made from it."""
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import MATCH_ID, setup_admin  # noqa: E402

from nexus import demo, pipeline, timeline  # noqa: E402
from nexus.analysis import findings as fnd  # noqa: E402
from nexus.i18n import tr  # noqa: E402
from nexus.stats import losses as lo  # noqa: E402
from nexus.stats import practice as pr  # noqa: E402

H = {"Origin": "http://localhost"}


def _f(rnd, kind, tags=None, where="", lost=True, team="R", **numbers):
    return {"round": rnd, "kind": kind, "tags": tags or [kind], "where": where, "lost": lost, "team": team, "numbers": numbers}


def _m(i, us, them):
    """us rounds won first, then them lost."""
    return NS(match_id=f"m{i}", map_name="Haven", started_at=f"2026-12-{20 - i:02d}T20:00:00Z", team_rounds_won={"R": us, "B": them}, other_team=lambda t: "B",
              rounds=[NS(number=n + 1, winning_team="R" if n < us else "B") for n in range(us + them)])


FOUND = [_f(8, "lead_thrown", lead=2), _f(8, "post_plant", where="A"), _f(9, "lead_thrown", lead=1), _f(9, "retake", where="B"), _f(10, "retake", where="B"),
         _f(11, "retake", where="B"), _f(12, "opening", ["opening", "untraded"]), _f(13, "untraded", ["untraded", "isolated"]), _f(14, "buy"),
         _f(2, "retake", lost=False), _f(15, "retake", team="B")]


def test_each_lost_round_has_one_cause():
    c = lo.causes_of(FOUND, "R")
    assert c == {8: ("lead", ""), 9: ("retake", "B"), 10: ("retake", "B"), 11: ("retake", "B"), 12: ("first", ""), 13: ("alone", ""), 14: ("buy", "")}
    d = lo.analyse([(_m(0, 7, 13), "R"), (_m(1, 13, 7), "R"), (_m(2, 7, 13), "R")], lambda m, t: FOUND)
    assert len(d["matches"]) == 2 and d["rounds"] == 26 and d["causes"][0]["key"] == "retake" and d["causes"][0]["n"] == 6 and d["causes"][0]["site"] == "B"
    assert d["other"] == 26 - 14 and d["causes"][0]["refs"][0] == ("m0", 9, "Haven")
    its = lo.items(d)
    assert [x["title"] for x in its] == ["Retakes on B (from your losses)"] and "6 of your 26 lost rounds in the last 2 losses" in its[0]["detail"]
    assert lo.analyse([(_m(1, 13, 7), "R")], lambda m, t: FOUND) is None and lo.items(None) == []


def test_every_item_has_its_german():
    for key, (title, what, _d, _h) in lo.CAUSES.items():
        for site in ("", "A"):
            it = lo.items({"rounds": 20, "matches": [1, 2], "causes": [{"key": key, "n": 9, "share": .45, "site": site}]})[0]
            assert tr(it["title"], "de") != it["title"] and tr(it["detail"], "de") != it["detail"], it
        assert tr(title, "de") != title or title == "Post-plants" and tr(what, "de") != what


def test_the_plan_takes_one_per_day():
    x = [{"key": k, "title": k, "detail": "d", "minutes": 20} for k in ("a", "b")]
    p = pr.build("2026-W52", date(2026, 12, 21), {"days": [1, 3], "minutes": 90}, {"losses": x})
    assert [[i["title"] for i in d["items"] if i["kind"] == "loss"] for d in p["days"]] == [["a"], ["b"]]


def test_a_real_match_and_the_page(app):
    c = setup_admin(app)
    ext = app.extensions["nexus"]
    store = ext["store"]
    m = pipeline.load_match_from_file(store.data_dir / "cache" / "matches" / f"{MATCH_ID}.json")
    team = min(m.team_rounds_won, key=m.team_rounds_won.get)
    c2 = lo.causes_of(fnd.as_dicts(fnd.find(timeline.of(m), team)), team)
    assert set(c2) <= {r.number for r in m.rounds if r.winning_team != team}
    tid = demo.create(store, ext["stats"], store.user_by_name("manuel").id, seed=1)
    ext["team_cached"] = lambda *a: lo.analyse([(_m(0, 7, 13), "R"), (_m(2, 7, 13), "R")], lambda *_: FOUND) if a[0] == "losses" else a[3]()
    page = c.get(f"/teams/{tid}/practice").get_data(as_text=True)
    assert "What your last losses were lost on" in page and "Retakes lost" in page
    r = c.post(f"/teams/{tid}/practice", data={"action": "losses"}, headers=H)
    assert r.status_code == 302
