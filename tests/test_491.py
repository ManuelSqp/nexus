"""4.91: Availability in three views (week, the default; season; a 24-hour calendar) with filters (matches, Premier
practice, scrims & training, team practice), remembered per person; team practice and event lengths as columns."""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import premier_schedule as ps  # noqa: E402
from nexus.stats import teamcal as tc  # noqa: E402
from nexus.web import availability as av  # noqa: E402

ROOT = Path(__file__).parent.parent
MON = datetime.date(2026, 11, 30)


def test_columns():
    cols = av.event_days({"time": "19:00"}, ps.BUILTIN, [{"id": "a1b2c3d4", "date": "2026-12-06", "time": "20:00", "kind": "scrim", "minutes": 150}],
                         MON, 7, playoffs=False, practice={"days": [1], "time": "18:30", "minutes": 75})
    got = [(c["label"], c["kind"], c["time"], c["minutes"]) for c in cols]
    assert got == [("Tue 01.12.", "team", "18:30", 75), ("Wed 02.12.", "practice", "19:00", 60), ("Thu 03.12.", "match", "19:00", 90),
                   ("Fri 04.12.", "practice", "19:00", 60), ("Sun 06.12.", "event", "20:00", 150)]
    assert cols[0]["day"] == "2026-12-01#t" and av.SHOW_OF == {"match": "match", "practice": "premier", "event": "scrim", "team": "team"}
    assert av.clean_event({"date": "2026-12-01", "minutes": "999"}, [])["minutes"] == 120
    assert av.clean_event({"date": "2026-12-01", "minutes": "180"}, [])["minutes"] == 180
    # in the calendar feed, an event's own length
    ev = tc.from_columns([cols[-1]], "Squad")
    assert ev[0]["end"] - ev[0]["start"] == datetime.timedelta(minutes=150)


def test_views(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pids = [add_profile(c, name=n, tag="#EUW") for n in ("Ka", "Obi")]
    uid = store.user_by_name("manuel").id
    store.update_user(uid, display_name=store.profile(pids[0]).riot_id)
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": p, "kind": "starter"} for p in pids], maps=["Lotus"])
    today = datetime.date.today()
    d = lambda k: (today + datetime.timedelta(days=k)).isoformat()              # noqa: E731
    monkeypatch.setattr(ps, "BUILTIN", {"id": "T", "source": "t", "playoffs": None,
                                        "weeks": [{"week": 1, "map": "Lotus", "starts": d(-10), "ends": d(30)}]})
    info = store.team(tid).sync_info
    info["brief"] = {"days": list(range(7)), "time": "19:00"}
    store.update_team(tid, sync=info)
    c.post(f"/teams/{tid}/practice", data={"days": [str(i) for i in range(7)], "time": "17:00", "minutes": "60"})
    base = f"/teams/{tid}/premier/availability"
    # the week (default): Monday to Sunday, every day, with team practice
    page = c.get(base).data.decode()
    monday = today - datetime.timedelta(days=today.weekday())
    assert 'aria-current="page">Week<' in page and f"{monday.day:02d}.{monday.month:02d}. – " in page
    assert f'data-day="{monday.isoformat()}#t"' in page and f'data-day="{monday.isoformat()}"' in page and "Team practice 17:00" in page
    # next week, and the filters: only matches
    page = c.get(base + "?w=1&show=match").data.decode()
    nm = monday + datetime.timedelta(weeks=1)
    assert f'data-day="{nm.isoformat()}"' in page and "#t" not in page.split('id="av"')[1].split("</table>")[0]
    assert 'class="fpill on" aria-pressed="true"' in page and "show=match%2Cteam" in page.replace(",", "%2C")
    # remembered: no parameters, the same filters
    prefs = json.loads(store.user(uid).prefs)
    assert prefs["avail"] == {"view": "week", "show": ["match"]}
    page = c.get(base).data.decode()
    assert "Team practice 17:00" not in page
    # the season view: the stage week by week, the current week marked
    page = c.get(base + "?view=season&show=match,premier,scrim,team").data.decode()
    assert 'aria-current="page">Season<' in page and 'class="srow cur' in page and "Week 1 · Lotus" in page
    # the calendar: blocks at their time, side by side when they overlap; the side panel's data
    store.set_availability(tid, pids[1], monday.isoformat(), "yes", "", uid)
    page = c.get(base + "?view=calendar").data.decode()
    assert 'id="cal24"' in page and 'class="cblk k-team' in page and 'class="cblk k-match' in page
    top = round((17 * 60) / 14.4, 3)
    assert f"top:{top}%" in page and "width:calc(100.0% - 6px)" in page
    data = json.loads(page.split('id="cal-data">')[1].split("</script>")[0])
    assert data["panel"][monday.isoformat()]["states"][str(pids[1])] == "yes" and data["me"] == pids[0]
    assert data["names"][str(pids[0])] == "Ka"
    # an overlap: a scrim at the same time as the match
    c.post(f"/teams/{tid}/premier/events", data={"kind": "scrim", "date": d(1), "time": "19:00", "minutes": "90"})
    page = c.get(base + "?view=calendar&w=" + ("1" if today.weekday() == 6 else "0")).data.decode()
    assert "width:calc(50.0% - 6px)" in page and "left:calc(50.0% + 3px)" in page
    # team practice marks: its own key
    assert c.post(f"/api/teams/{tid}/availability", json={"day": monday.isoformat() + "#t", "state": "maybe"}).status_code == 200
    # the account settings form keeps the remembered view
    c.post("/account", data={"look": "1", "style": "classic"})
    assert json.loads(store.user(uid).prefs).get("avail", {}).get("view") == "calendar"


def test_german_and_version():
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Week", "Season", "Calendar", "Show", "Matches", "Premier practice", "Scrims & training", "Team practice", "This week",
              "Length", "nothing", "Premier break",
              "Click a block to see who's playing and give your answer; click an empty hour to add a scrim or training match there."):
        assert k in de, k
    assert not any("ß" in v for v in de.values())
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 91)
    assert "## 4.91" in (ROOT / "CHANGELOG.md").read_text()
    assert f"**Version {nexus.__version__}**" in (ROOT / "README.md").read_text()
