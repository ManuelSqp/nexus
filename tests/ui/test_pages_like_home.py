"""5.161.0: the other pages look like Home: the picture at the top, the big numbers with arrows, rows with pictures."""
from pathlib import Path

from helpers import add_profile, setup_admin

from nexus.stats import deathreview
from nexus.stats.aggregate import summary
from nexus.web import tiles

ROOT = Path(__file__).parents[2]


def _row(i, **kw):
    return {"match_id": f"m{i}", "source": "full", "map": "Bind", "agent": "Jett", "queue": "competitive", "won": 1.0,
            "kills": 20, "deaths": 10, "assists": 4, "rounds": 20, "acs": 240, "adr": 150, "kast": 16, "fk": 3, "fd": 1,
            "started_at": f"2026-12-{28 - i % 28:02d}T19:00:00Z", "score": "13-7",
            "sides": {"attack": [10, 6], "defense": [10, 7]}, "openings": [], "deaths_at": [], "kills_at": [], **kw}


def test_stats_arrows_compare_the_last_games_with_the_ones_before():
    rows = [_row(i) for i in range(20)] + [_row(i + 20, won=0.0, kills=10) for i in range(20)]
    out = tiles.stats(rows, summary(rows))
    t = {x["label"]: x for x in out["tiles"]}
    assert (out["n"], out["before"]) == (20, 20)
    assert t["Win %"]["value"] == "50 %" and t["Win %"]["change"] == "100 %" and t["Win %"]["good"]
    assert t["K/D"]["change"] == "1.00" and "change" not in t["ACS"]                   # no change: no arrow
    few = tiles.stats(rows[:22], summary(rows[:22]))
    assert few["before"] == 0 and not any("change" in x for x in few["tiles"])


def _deaths(share_new, share_old):
    items = [{"match_id": f"m{g}", "isolated": i < (share_new if g < 10 else share_old), "traded": False}
             for g in range(20) for i in range(10)]
    return {"items": items, "n": 200, "matches": 20, "isolated": sum(x["isolated"] for x in items), "traded": 0,
            "cost_iso": .25, "cost_rest": .14}


def test_fewer_deaths_alone_is_good():
    rows = [_row(i) for i in range(20)]
    t = tiles.deaths(_deaths(2, 6), rows)["tiles"][0]
    assert t["value"] == "40 %" and t["change"] == "40 %" and not t["up"] and t["good"]
    t = tiles.deaths(_deaths(6, 2), rows, {"share": .3, "caught": 3, "fights": 10})["tiles"]
    assert t[0]["up"] and t[0]["good"] is False and t[-1]["label"] == "Caught looking away"


def test_pages_have_the_picture_and_rows(app, monkeypatch):
    c = setup_admin(app)
    pid = add_profile(c)
    sr = app.extensions["nexus"]["stats"]
    g = sr.games(pid).load()
    card = "9fb348bc-41a0-91ad-8a3e-818035c4e561"
    g["games"] = {f"m{i}": _row(i, card=card) for i in range(30)}
    sr.games(pid).save(g)
    page = c.get(f"/profiles/{pid}/stats").get_data(as_text=True)
    assert 'class="avatar ph-av"' in page and f"/card-art/{card}/small" in page and "/map-image/Bind" in page
    assert 'class="rowt"' in page and "Your numbers" in page and "against the 10 before" in page
    d = _deaths(6, 2)
    for x in d["items"]:
        x.update(round=3, t=20, side="attack", cost=.2, near=20.0, where="B Long", weapon="Vandal", won=False, map="Bind",
                 agent="Jett", date="2026-12-20", url="")
    d.update(spots=[{"map": "Bind", "where": "B Long", "side": "attack", "n": 9, "isolated": 6, "cost": 2.0}], lines=["Go together."])
    monkeypatch.setattr(deathreview, "review", lambda *a, **k: d)
    page = c.get(f"/profiles/{pid}/deaths").get_data(as_text=True)
    assert "Alone when you died" in page and page.count(">Watch</a>") == 40 and "Show more" in page and "Go together." in page
    assert c.get(f"/profiles/{pid}/training").get_data(as_text=True).count("ph-av") == 1


def test_a_picture_only_for_a_players_own_address(app):
    f = app.jinja_env.globals["card_of_url"]
    with app.test_request_context():
        assert f("/profiles/1/../2") == f("javascript:1") == f(None) == ""


def test_home_keeps_its_own_boxes():
    css = (ROOT / "nexus/web/static/blocks.css").read_text()
    page = (ROOT / "nexus/web/templates/index.html").read_text()
    assert page.index("blocks.css") < page.index("pages/index.css") and ".pf-head5{" in css and ".li{" in css


def _late(kind, won, i):
    return {"kind": kind, "won": won, "vs": 1, "diff": 0, "round": 3, "side": "attack", "label": "1v1", "kills": 1, "survived": False,
            "match_id": f"m{i}", "map": "Bind", "agent": "Jett", "date": "2026-12-20", "url": ""}


def test_late_rounds_arrows_need_enough_rounds():
    items = [_late("clutch", i < 10, i) for i in range(40)] + [_late("retake", True, i) for i in range(39)]
    out = tiles.late({"items": items})
    t = {x["label"]: x for x in out["tiles"]}
    assert out["n"] == 20 and t["Clutches won"]["change"] == "50 %" and t["Clutches won"]["good"] and t["Clutches won"]["more"] == "10 of 40"
    assert "change" not in t["Retakes won"] and t["Retakes won"]["sub"] == "39 of 39" and t["Post-plants won"]["value"] == "–"
    assert tiles.late({"items": items[:5]})["n"] == 0


def test_rounds_clutches_and_progress_use_the_same_boxes(app, monkeypatch):
    from nexus.stats import latereview as lr
    c = setup_admin(app)
    pid = add_profile(c)
    sr = app.extensions["nexus"]["stats"]
    g = sr.games(pid).load()
    g["games"] = {f"m{i}": _row(i) for i in range(30)}
    sr.games(pid).save(g)
    b = lr._bucket
    items = [_late("clutch", i % 2 == 0, i) for i in range(30)]
    empty = {k: b([]) for k in ("ahead", "even", "behind")}
    d = {"items": items, "matches": 30, "clutch": {v: b(items if v == 1 else []) for v in range(1, 6)}, "clutch_all": b(items), "postplant": empty,
         "postplant_all": b([]), "retake": empty, "retake_all": b([]), "lines": ["Practise the 1v1."]}
    monkeypatch.setattr(lr, "review", lambda *a, **k: d)
    page = c.get(f"/profiles/{pid}/late-rounds").get_data(as_text=True)
    assert page.count(">Watch</a>") == 30 and "Show more" in page and "Practise the 1v1." in page and page.count("None yet") == 2 and "15/30" in page
    page = c.get(f"/profiles/{pid}/progress").get_data(as_text=True)
    assert "blocks.css" in page and page.index('class="mgrid"') < page.index('id="records"') and "Your goal" in page
    assert c.get(f"/profiles/{pid}/rounds").status_code == 200
