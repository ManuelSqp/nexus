"""4.95: the practice streak (every day you practised counts: aim trainer, drills on the maps, sound, callouts, or
ticked) and the monthly report (practice, matches, the aim trainer and the drills, this month against the last)."""
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import monthly as mo  # noqa: E402

ROOT = Path(__file__).parent.parent
TODAY = dt.date(2026, 11, 30)


def ts(day: str, h: int = 18) -> float:
    d = dt.date.fromisoformat(day)
    return dt.datetime(d.year, d.month, d.day, h).timestamp()


def test_days_and_streak():
    days = mo.practice_days([{"s": "grid", "d": "2026-11-30"}, {"s": "grid", "t": ts("2026-11-28")}],
                            {"g-hold-x": [{"at": ts("2026-11-29"), "reps": [1.0]}]}, [{"d": "2026-11-27"}],
                            [{"t": ts("2026-11-20")}], ["2026-11-26", "2026-11-10"])
    assert days["2026-11-30"] == {"trainer"} and days["2026-11-29"] == {"drills"} and days["2026-11-27"] == {"sound"}
    assert days["2026-11-20"] == {"callouts"} and days["2026-11-26"] == {"ticked"}
    st = mo.streak(days, TODAY)
    assert st["now"] == 5 and st["best"] == 5 and st["today"] and len(st["last28"]) == 28 and st["total"] == 7
    # today not done yet: the run up to yesterday still counts
    st = mo.streak({k: v for k, v in days.items() if k != "2026-11-30"}, TODAY)
    assert st["now"] == 4 and not st["today"]
    assert mo.streak({}, TODAY)["now"] == 0


def test_report():
    rows = [{"started_at": "2026-11-0%dT20:00:00Z" % i, "won": 1.0, "rounds": 20, "kills": 20, "deaths": 10, "acs": 250,
             "adr": 160, "shots": [30, 60, 10], "fk": 4, "fd": 2} for i in range(1, 6)]
    rows += [{"started_at": "2026-10-1%dT20:00:00Z" % i, "won": 0.0, "rounds": 20, "kills": 12, "deaths": 16, "acs": 180,
              "adr": 120, "shots": [15, 70, 15], "fk": 1, "fd": 4} for i in range(1, 6)]
    trainer = [{"s": "grid", "score": 100 + i, "d": "2026-11-1%d" % i} for i in range(4)]
    trainer += [{"s": "grid", "score": 80 + i, "d": "2026-10-1%d" % i} for i in range(4)]
    trainer += [{"s": "grid", "score": 999, "d": "2026-11-20", "k": [1.2, 1]}]            # made harder: left out
    drills = {"g-hold-a": [{"at": ts("2026-11-1%d" % i), "kind": "hold", "reps": [0.4, 0.5]} for i in range(3)] +
                          [{"at": ts("2026-10-1%d" % i), "kind": "hold", "reps": [0.6, 0.7]} for i in range(3)]}
    days = mo.practice_days(trainer, drills, [], [], [])
    r = mo.report(dt.date(2026, 11, 1), rows, trainer, drills, days, names={"grid": "Gridshot"},
                  drill_names={"hold": "Hold an angle"}, higher={"track"}, today=TODAY)
    assert r["month"] == "2026-11" and r["prev"] == "2026-10" and r["next"] == "" and r["before_label"] == "October"
    m = {x["key"]: x for x in r["matches"]["rows"]}
    assert m["win"]["now"] == 100 and m["win"]["before"] == 0 and m["win"]["trend"] == "better"
    assert m["kd"]["now"] == 2.0 and m["hs"]["now"] == 30.0 and m["open"]["now"] == 10 and m["open"]["before"] == -15
    assert r["aim"]["up"][0]["name"] == "Gridshot" and r["aim"]["up"][0]["now"] == 102 and r["aim"]["up"][0]["pct"] == 25
    assert r["drills"][0]["name"] == "Hold an angle" and r["drills"][0]["trend"] == "better"
    assert "Gridshot" in r["better"] and "Hold an angle" in r["better"] and "Win rate" in r["better"]
    assert r["practice"]["days"] == 5 and r["practice"]["before"] == 4 and len(r["practice"]["cal"]) == 30
    old = mo.report(dt.date(2026, 10, 1), rows, trainer, drills, days, today=TODAY)
    assert old["next"] == "2026-11"
    assert mo.month_of("2026-13") == dt.date.today().replace(day=1) and mo.month_of("2026-02") == dt.date(2026, 2, 1)


def test_pages(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    sr = app.extensions["nexus"]["stats"]
    base = sr.games(pid).path.parent
    base.mkdir(parents=True, exist_ok=True)
    today = dt.date.today()
    (base / "trainer.json").write_text(json.dumps({"runs": [{"s": "grid", "score": 90, "d": (today - dt.timedelta(days=i)).isoformat()} for i in range(3)]}))
    page = c.get(f"/profiles/{pid}/today").data.decode()
    assert '<span class="n">3</span>' in page and "Done for today." in page and f"/profiles/{pid}/month" in page
    page = c.get(f"/profiles/{pid}/month").data.decode()
    assert "Monthly report: " in page and "days practised" in page and "Aim trainer" in page and "Drills on the maps" in page
    assert c.get(f"/profiles/{pid}/month?m=2026-01").status_code == 200
    home = c.get("/").data.decode()
    assert "3-day streak" in home or "streak" in home
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 95, 0)
    assert store is not None


def test_sens_finder_parts():
    """4.95: the sens finder draws a fresh mix of parts every session from a bigger pool."""
    from nexus.stats import trainer as tr
    for k in ("fw", "fv", "fm", "sp", "sw", "rf", "bs", "mi", "ts", "tt", "tj", "to"):
        assert k in tr.PARTS
    assert all(k.startswith("t") for k in ("tc", "tf", "tr", "ts", "tt", "tj", "to"))      # tracking: 0..1
    s = tr.clean_sens_session({"base": 0.4, "mode": "standard", "tests": [
        {"sens": 0.4, "click": 100, "track": 0.5, "parts": {"sp": 40.5, "to": 0.61, "zz": 3}} for _ in range(4)]})
    assert s["tests"][0]["parts"] == {"sp": 40.5, "to": 0.61}
    js = (ROOT / "nexus/web/static/trainer.js").read_text()
    assert "function freshSegs(m)" in js and "segs: freshSegs(m)" in js and "This time each round is:" in js
