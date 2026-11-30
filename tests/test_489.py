"""4.89: the Premier break: no Premier days between two stages (not even ticked ones), the stage's real end (weekly
matches until Friday 4 December, playoffs 5 and 6 December), the playoff days only while the team can still make it."""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import premier_schedule as ps  # noqa: E402
from nexus.web import availability as av  # noqa: E402

ROOT = Path(__file__).parent.parent
MON = datetime.date(2026, 11, 30)


def test_builtin_and_chance():
    assert ps.BUILTIN["weeks"][-1]["ends"] == "2026-12-04" and ps.BUILTIN["playoffs"] == {"starts": "2026-12-05", "ends": "2026-12-06", "maps": []}
    assert ps.stage_end(ps.BUILTIN) == "2026-12-06" and ps.stage_end(None) == ""
    ch = ps.playoff_chance(150, ps.BUILTIN, "2026-11-30")             # one week left: 350 at most
    assert ch == {"points": 150, "max": 350, "need": 600, "in": False, "out": True}
    assert ps.playoff_chance(450, ps.BUILTIN, "2026-11-30")["out"] is False
    assert ps.playoff_chance(600, ps.BUILTIN, "2026-12-03")["in"] is True
    assert ps.playoff_chance(None, ps.BUILTIN, "2026-11-30") is None


def test_days():
    cfg = {"days": [5, 6], "time": "19:00"}
    cols = av.event_days(cfg, ps.BUILTIN, [], MON, 14)
    got = [(c["label"], c["what"]) for c in cols]
    assert got == [("Wed 02.12.", "Premier practice"), ("Thu 03.12.", "Match"), ("Fri 04.12.", "Premier practice"),
                   ("Sat 05.12.", "Playoffs"), ("Sun 06.12.", "Playoffs")]          # nothing after the stage, ticked or not
    cols = av.event_days(cfg, ps.BUILTIN, [], MON, 14, playoffs=False)
    assert [c["label"] for c in cols] == ["Wed 02.12.", "Thu 03.12.", "Fri 04.12."]
    ev = [{"id": "a1b2c3d4", "date": "2026-12-12", "time": "19:00", "kind": "scrim", "title": "vs Rivals"}]
    cols = av.event_days(cfg, ps.BUILTIN, ev, datetime.date(2026, 12, 7), 14)
    assert [(c["label"], c["kind"]) for c in cols] == [("Sat 12.12.", "event")]       # the break: only your events


def test_page(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pids = [add_profile(c, name=n, tag="#EUW") for n in ("Ka", "Obi")]
    uid = store.user_by_name("manuel").id
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": p, "kind": "starter"} for p in pids], maps=["Lotus"])
    today = datetime.date.today()
    d = lambda k: (today + datetime.timedelta(days=k)).isoformat()           # noqa: E731
    # a stage that ends in 5 days (week until +3, playoffs +4 and +5)
    monkeypatch.setattr(ps, "BUILTIN", {"id": "T", "source": "t", "weeks": [{"week": 1, "map": "Lotus", "starts": d(-2), "ends": d(3)}],
                                        "playoffs": {"starts": d(4), "ends": d(5), "maps": []}})
    page = c.get(f"/teams/{tid}/premier/availability?view=season").data.decode()          # 4.91: the stage in one view
    end = av.label_of(today + datetime.timedelta(days=5))
    assert f"The stage ends on {end}" in page and "Riot hasn&#39;t announced" in page.replace("hasn't", "hasn&#39;t")
    assert f'title="{av.label_of(today + datetime.timedelta(days=6))} ·' not in page           # nothing after the stage
    # the points: out of reach, the playoff days stay (4.92.1), marked not qualified
    info = store.team(tid).premier_info if hasattr(store.team(tid), "premier_info") else {}
    store.update_team(tid, premier={**info, "name": "Squad", "tag": "SQ", "placement": {"points": 150, "division": 13}})
    page = c.get(f"/teams/{tid}/premier/availability").data.decode()
    po = f'title="{av.label_of(today + datetime.timedelta(days=4))} · Playoffs'
    assert "Playoffs: out of reach this stage" in page and "can get to 350 at most" in page and po + " (not qualified)" in page
    assert "you can say who&#39;s in anyway" in page.replace("who's", "who&#39;s")
    store.update_team(tid, premier={**info, "name": "Squad", "tag": "SQ", "placement": {"points": 650, "division": 13}})
    page = c.get(f"/teams/{tid}/premier/availability").data.decode()
    assert "you&#39;re in with 650 points" in page.replace("you're", "you&#39;re") and po in page
    # the break: the next stage known (it starts in 10 days)
    monkeypatch.setattr(ps, "BUILTIN", {"id": "T2", "source": "t", "weeks": [{"week": 1, "map": "Bind", "starts": d(10), "ends": d(14)}],
                                        "playoffs": None})
    page = c.get(f"/teams/{tid}/premier/availability").data.decode()
    assert "Premier break." in page and f"The next stage starts on <b>{av.label_of(today + datetime.timedelta(days=10))}</b> (Bind first)" in page
    # no match-day ping or brief between stages
    info = store.team(tid).sync_info
    info["brief"] = {"days": list(range(7)), "time": "20:00"}
    store.update_team(tid, sync=info)
    assert app.extensions["nexus"]["avail_ping"](store.team(tid), today)[0] is None


def test_german_and_version():
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Premier break.", "The stage ends on", "The next stage starts on", "Playoffs: out of reach this stage.",
              "Premier break: no Premier days in the next two weeks."):
        assert k in de, k
    assert not any("ß" in v for v in de.values())
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 89)
    assert "## 4.89" in (ROOT / "CHANGELOG.md").read_text()
    assert f"**Version {nexus.__version__}**" in (ROOT / "README.md").read_text()
