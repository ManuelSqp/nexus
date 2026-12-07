"""4.37: the weekly aim report and the team's aim board with a weekly challenge."""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from helpers import add_profile, make_user, setup_admin  # noqa: E402,F401

from nexus import docstore as ds  # noqa: E402
from nexus.stats import aimweek as aw  # noqa: E402

TODAY = date(2026, 11, 13)                          # a Friday; the week started Monday the 9th


def run(sid, d, **kw):
    r = {"s": sid, "score": kw.pop("score", 1000), "sec": 40, "t": 1, "d": d.isoformat()}
    if sid.startswith("track"):
        r["on"] = kw.pop("on", 0.5)
    else:
        r.update(hits=40, shots=50, acc=0.8, ms=450)
    r.update(kw)
    return r


def test_report():
    last_week = TODAY - timedelta(days=7)
    runs = [run("track", last_week, on=0.3) for _ in range(4)] + [run("track", TODAY, on=0.7, score=1200) for _ in range(4)]
    runs += [run("grid", last_week, score=2000), run("grid", TODAY, score=2500), run("grid", TODAY, score=9000, k=[0.8, 1.2])]
    rep = aw.report(runs, today=TODAY)
    assert rep["week"] == "2026-W46" and rep["runs"] == 6 and rep["days"] == 1 and rep["minutes"] == 4
    tracking = next(s for s in rep["skills"] if s["id"] == "tracking")
    assert tracking["change"] > 0 and tracking["played"] == 4
    assert [b["id"] for b in rep["bests"]] == ["grid", "track"] and rep["bests"][0]["best"] == 2500   # adapted round left out
    assert rep["next"]["why"] in ("weakest", "untried")


def test_challenge_and_board():
    assert aw.challenge_of({}, "2026-W46") in aw.CHALLENGES
    assert aw.challenge_of({"2026-W46": "spider"}, "2026-W46") == "spider"
    a = {"name": "A", "pid": 1, "runs": [run("grid", TODAY, score=3000), run("grid", TODAY, score=3500)]}
    b = {"name": "B", "pid": 2, "runs": [run("grid", TODAY, score=4000), run("grid", TODAY - timedelta(days=8), score=9999)]}
    c = {"name": "C", "pid": 3, "runs": []}
    bd = aw.board([a, b, c], "grid", today=TODAY)
    assert [(x["name"], x["best"], x["tries"]) for x in bd["leaderboard"]] == [("B", 4000, 1), ("A", 3500, 2)]
    emb = aw.discord_embeds("Squad", bd, "Grid flicks")
    assert "Grid flicks" in emb[0]["description"] and "🥇 **B** 4000" in emb[0]["description"]


def test_pages(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    c.post(f"/profiles/{pid}/trainer/runs", json={"scenario": "grid", "score": 3000, "seconds": 45, "hits": 40, "shots": 45})
    aim = c.get(f"/profiles/{pid}/aim").data.decode()
    assert 'id="week"' in aim and "1 run<" in aim
    owner = store.user_by_name("manuel").id
    tid = store.create_team(owner, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "user_id": owner}])
    page = c.get(f"/teams/{tid}/aimboard").data.decode()
    assert "Challenge of the week" in page and "Leaderboard" in page
    c.post(f"/teams/{tid}/aimboard", data={"challenge": "grid"})
    page = c.get(f"/teams/{tid}/aimboard").data.decode()
    assert "Grid flicks" in page and "3000" in page and f"/profiles/{pid}/trainer?play=grid" in page
    assert c.post(f"/teams/{tid}/aimboard", data={"challenge": "nope"}).status_code == 400
    mate = make_user(app, c, "mate")
    store.add_team_access(tid, store.user_by_name("mate").id)
    assert mate.get(f"/teams/{tid}/aimboard").status_code == 200
    assert mate.post(f"/teams/{tid}/aimboard", data={"challenge": "spider"}).status_code == 403
    r = c.post(f"/teams/{tid}/aimboard", data={"post": "1"}, follow_redirects=True).data.decode()
    assert "No Discord channel set" in r
    assert ds.read(store.data_dir / "teams" / str(tid) / "aimboard.json")["challenges"]


def test_weekly_board_post_once_and_last_week(app, monkeypatch):
    """5.61: the weekly post goes out once a week (the focus retries every hour, the board didn't wait), shows the week
    that just ended, and nothing when nobody trained that week."""
    import datetime as dt
    import json as _json

    from helpers import add_profile, setup_admin
    from nexus.web import aimboard
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    sr = app.extensions["nexus"]["stats"]
    me = store.user_by_name("manuel")
    pid = add_profile(c)
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}],
                      discord={"focus_url": "https://discord.com/api/webhooks/1/abc"})
    posts = []
    monkeypatch.setattr(aimboard, "post", lambda url, content="", embeds=None, **k: posts.append(embeds))
    weekly = app.extensions["nexus"]["weekly_job"]
    import nexus.web.stats_views as sv
    monkeypatch.setattr(sr, "submit_focus", lambda *a, **k: "x", raising=False)
    last = dt.date.today() - dt.timedelta(days=7)
    f = sr.games(pid).path.parent / "trainer.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    try:
        weekly(store.team(tid))
    except Exception:
        pass
    assert posts == []                                          # nobody trained last week: nothing
    from nexus.web.aim import _write
    _write(f, {"runs": [{"s": "grid", "score": 50, "d": last.isoformat(), "t": 0, "sec": 300},
                        {"s": "grid", "score": 99, "d": dt.date.today().isoformat(), "t": 0, "sec": 300}]})
    store.set(f"aimboard_posted:{tid}", "")
    for _ in range(3):                                           # tried again every hour: posted once
        try:
            weekly(store.team(tid))
        except Exception:
            pass
    assert len(posts) == 1
    e = posts[0][0]
    from nexus.stats import aimweek as aw
    assert e["title"] == f"Aim board · {aw.week_label(last)}" and "that week" in e["description"]
    assert _json.dumps(e).count("99") == 0                        # this week's run isn't in last week's board
    assert sv is not None
