"""4.88: every Premier day in availability (matches Thu/Sat/Sun, the practice queue Wed/Fri, the playoffs) and the
team's own events (scrims, training matches), also in the week ahead and the calendar (web/availability.event_days)."""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import teamcal as tc  # noqa: E402
from nexus.web import availability as av  # noqa: E402

ROOT = Path(__file__).parent.parent
SCHED = {"weeks": [{"week": 7, "map": "Lotus", "starts": "2026-12-02", "ends": "2026-12-05"}],
         "playoffs": {"starts": "2026-12-06", "ends": "2026-12-06", "maps": []}}
MON = datetime.date(2026, 11, 30)


def test_event_days():
    ev = [{"id": "a1b2c3d4", "date": "2026-12-01", "time": "19:00", "kind": "scrim", "title": "vs Rivals", "map": "Lotus"}]
    cols = av.event_days({"time": "20:00"}, SCHED, ev, MON, 14)
    got = [(c["label"], c["kind"], c["what"], c["map"], c["ours"]) for c in cols]
    assert got == [("Tue 01.12.", "event", "Scrim", "Lotus", False),
                   ("Wed 02.12.", "practice", "Premier practice", "Lotus", False),
                   ("Thu 03.12.", "match", "Match", "Lotus", True),
                   ("Fri 04.12.", "practice", "Premier practice", "Lotus", False),
                   ("Sat 05.12.", "match", "Match", "Lotus", True),
                   ("Sun 06.12.", "match", "Playoffs", None, True)]                 # then the stage is over
    assert [c["day"] for c in cols][:3] == ["2026-12-01#ea1b2c3d4", "2026-12-02#p", "2026-12-03"]
    # your own match days: Sat and Sun; Thursday stays a Premier match day, not one of yours
    cols = av.event_days({"days": [5, 6], "time": "20:00", "practice_time": "18:00"}, SCHED, [], MON, 14)
    thu = next(c for c in cols if c["label"] == "Thu 03.12.")
    assert thu["ours"] is False and next(c for c in cols if c["label"] == "Sat 05.12.")["ours"] is True
    assert next(c for c in cols if c["kind"] == "practice")["time"] == "18:00"
    assert [c["label"] for c in cols if c["kind"] == "match" and c["label"].startswith("Sat")] == ["Sat 05.12."]   # 4.89: not after the stage
    # a week of your own (premier_days) and no schedule
    cols = av.event_days({"premier_days": {"1": "match", "3": "practice"}}, None, [], MON, 7)
    assert [(c["label"], c["kind"]) for c in cols] == [("Tue 01.12.", "match"), ("Thu 03.12.", "practice")]
    assert av.week_kinds({}) == av.PREMIER_WEEK and av.DEFAULT_DAYS == [3, 5, 6]
    # the form
    assert av.clean_event({"date": "2026-12-01", "time": "19:30", "kind": "training", "title": " x " * 40, "map": "Bind"}, ["Lotus"]) == \
        {"date": "2026-12-01", "time": "19:30", "kind": "training", "title": (" x " * 40).strip()[:60], "map": "", "minutes": 120}
    assert av.clean_event({"date": "soon"}, []) is None and av.clean_event({"date": "2026-12-01", "time": "25:00"}, []) is None
    assert av.clean_event({"date": "2026-12-01", "kind": "party"}, [])["kind"] == "other"
    # as calendar events (one without a time is left out)
    evs = tc.from_columns(av.event_days({"time": "20:00"}, SCHED, ev + [{"id": "00000000", "date": "2026-12-02", "time": "", "kind": "other"}],
                                        MON, 7), "Squad")
    assert [e["title"] for e in evs] == ["🤝 Squad Scrim: vs Rivals", "🎯 Squad Premier practice: Lotus", "🏆 Squad match: Lotus",
                                         "🎯 Squad Premier practice: Lotus", "🏆 Squad match: Lotus", "🏆 Squad playoffs"]
    assert evs[2]["uid"] == "match-2026-12-03" and evs[1]["uid"] == "2026-12-02-p"


def test_pages(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pids = [add_profile(c, name=n, tag="#EUW") for n in ("Ka", "Obi")]
    uid = store.user_by_name("manuel").id
    store.update_user(uid, display_name=store.profile(pids[0]).riot_id)
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": p, "kind": "starter"} for p in pids], maps=["Lotus"])
    today = datetime.date.today()
    tomorrow = (today + datetime.timedelta(days=1)).isoformat()
    # a scrim tomorrow: anyone in the team adds it
    r = c.post(f"/teams/{tid}/premier/events", data={"kind": "scrim", "date": tomorrow, "time": "19:00", "title": "vs Rivals", "map": "Lotus"})
    assert r.status_code == 302
    e = store.team(tid).sync_info["events"][0]
    assert e["kind"] == "scrim" and e["title"] == "vs Rivals" and e["by"] == uid and len(e["id"]) == 8
    assert c.post(f"/teams/{tid}/premier/events", data={"date": "x"}).status_code == 302 and len(store.team(tid).sync_info["events"]) == 1
    w = 1 if (today + datetime.timedelta(days=1)).weekday() == 0 else 0          # 4.91: the week view, the week of tomorrow
    page = c.get(f"/teams/{tid}/premier/availability?view=week&w={w}").data.decode()
    assert "Scrim 19:00" in page and "vs Rivals" in page and f'data-day="{tomorrow}#e{e["id"]}"' in page
    assert 'id="events"' in page and "Make a calendar link" in page                  # the calendar link here too
    # mark the scrim: its own key, the match days untouched
    r = c.post(f"/api/teams/{tid}/availability", json={"day": f"{tomorrow}#e{e['id']}", "state": "yes"})
    assert r.status_code == 200, r.data
    assert store.availability(tid, [f"{tomorrow}#e{e['id']}"])[(pids[0], f"{tomorrow}#e{e['id']}")]["state"] == "yes"
    assert c.post(f"/api/teams/{tid}/availability", json={"day": f"{tomorrow}#x", "state": "yes"}).status_code == 400
    # the week ahead and the calendar
    wk = app.extensions["nexus"]["week_ahead"](store.team(tid), datetime.datetime.now())
    ev = next(x for d in wk for x in d["events"] if x["kind"] == "event")
    assert ev["what"] == "Scrim" and ev["title"] == "vs Rivals" and ev["yes"] == 1
    r = c.post(f"/teams/{tid}/calendar", data={"back": "availability"})
    assert r.headers["Location"].endswith(f"/teams/{tid}/premier/availability?cal=1#calendar")
    assert 'name="back" value="availability"' in page
    r = c.post(f"/teams/{tid}/calendar", data={"back": "https://evil.example/"})          # only a page name: else Practice
    assert r.headers["Location"].endswith(f"/teams/{tid}/practice#calendar")
    tok = store.team(tid).sync_info["calendar"]["token"]
    body = app.test_client().get(f"/teams/{tid}/calendar/{tok}.ics").data.decode().replace("\r\n ", "")
    assert "SUMMARY:🤝 Squad Scrim: vs Rivals" in body
    # the settings: a Premier week of your own and the practice time
    c.post(f"/teams/{tid}/premier/settings", data={"days": ["5", "6"], "time": "20:00", "before": "60", "pd_2": "practice", "pd_3": "match",
                                                    "pd_5": "match", "pd_6": "match", "practice_time": "18:30"})
    b = store.team(tid).sync_info["brief"]
    assert b["premier_days"] == {"2": "practice", "3": "match", "5": "match", "6": "match"} and b["practice_time"] == "18:30"
    # remove it: the owner (or whoever added it)
    assert c.post(f"/teams/{tid}/premier/events", data={"delete": e["id"]}).status_code == 302
    assert store.team(tid).sync_info["events"] == []


def test_german_and_version():
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Scrims and training matches", "Premier practice", "Scrim", "Training match", "Tournament", "Premier days",
              "Your match days", "Practice queue at", "Add a scrim or training match", "Against / note", "Event removed."):
        assert k in de, k
    assert not any("ß" in v for v in de.values())
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 88)
    assert "## 4.88" in (ROOT / "CHANGELOG.md").read_text()
    assert f"**Version {nexus.__version__}**" in (ROOT / "README.md").read_text()
