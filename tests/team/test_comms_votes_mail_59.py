"""5.59: comms with a track per speaker (who said what, first calls, quiet when it's tight), the stage wrap-up on
Discord, voting for the strat of the week, and your week by email."""
import datetime as dt
import io
import json
import zipfile
from pathlib import Path

from helpers import MATCH_ID, make_user, setup_admin
from test_discord_bot import _setup

from nexus.stats import comms as cm
from nexus.stats import season
from nexus.stats import weekmail as wm

ROOT = Path(__file__).parents[2]


# ------------------------------------------------------------------------------------------------ comms per speaker
def test_speaker_names_and_tracks(tmp_path):
    assert [cm.speaker_of(x) for x in ("1-adv1ce.flac", "craig-AbC12-2-Mate_0.ogg", "3 Rico#1234.flac", "dir/4-Ka-Lee.ogg")] == \
        ["adv1ce", "Mate", "Rico", "Ka-Lee"]
    z = tmp_path / "craig.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("1-adv1ce.flac", b"a" * 10)
        f.writestr("../../evil/2-Mate.ogg", b"b" * 10)          # a path out of the folder: only the name is used
        f.writestr("info.txt", "Craig recording")
        f.writestr("notes/", "")
        f.writestr(".hidden.flac", b"x")
    out = tmp_path / "out"
    tracks = cm.tracks_from_zip(z, out)
    assert [w for _p, w in tracks] == ["Mate", "adv1ce"] or [w for _p, w in tracks] == ["adv1ce", "Mate"]
    assert all(Path(p).parent == out and Path(p).name.startswith("track") for p, _w in tracks)
    assert not (tmp_path / "evil").exists() and sorted(x.name for x in out.iterdir()) == sorted(Path(p).name for p, _ in tracks)
    empty = tmp_path / "e.zip"
    with zipfile.ZipFile(empty, "w") as f:
        f.writestr("readme.txt", "x")
    try:
        cm.tracks_from_zip(empty, tmp_path / "o2")
        raise AssertionError("no tracks")
    except ValueError as e:
        assert "No audio tracks" in str(e)
    m = cm.merge([("Ka", [{"start": 5, "end": 6, "text": "b"}]), ("Obi", [{"start": 2, "end": 3, "text": "a"}])])
    assert [(s["who"], s["text"]) for s in m] == [("Obi", "a"), ("Ka", "b")]


def test_speakers():
    def rnd(n, won, lines, first=True):
        return {"number": n, "won": won, "called_first": first,
                "lines": [{"t": t, "text": x, "who": w} for t, w, x in lines]}
    aligned = []
    for n in range(1, 21):                       # 9–8 after 17 rounds: rounds 18 to 20 are tight
        won = n % 2 == 1
        if n >= 18:
            lines = [(3, "Ka", "one B"), (8, "Ka", "rotate now")]
        else:
            lines = [(2, "Obi", "push A main go go"), (5, "Ka", "one B site")]
        aligned.append(rnd(n, won, lines))
    sp = {x["who"]: x for x in cm.speakers(aligned)}
    assert set(sp) == {"Ka", "Obi"}
    assert sp["Obi"]["first_calls"] == 17 and sp["Ka"]["first_calls"] == 3
    assert sp["Obi"]["quiet_tight"] and not sp["Ka"]["quiet_tight"] and sp["Obi"]["per_tight"] == 0.0
    assert sp["Obi"]["share"] + sp["Ka"]["share"] in (99, 100, 101)
    assert cm.speakers([rnd(1, True, [])]) == []
    assert cm._tight([{"number": 1, "won": True}]) == set()


def test_multitrack_upload(app, monkeypatch):
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    said = {"track00.flac": [{"start": 75, "end": 77, "text": "push B main now"}],
            "track01.ogg": [{"start": 80, "end": 82, "text": "one down B main"}]}
    app.extensions["nexus"]["comms_transcribe"] = lambda path: said[Path(path).name]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as f:
        f.writestr("1-adv1ce.flac", b"a")
        f.writestr("2-Mate.ogg", b"b")
    buf.seek(0)
    data = {"match_id_other": MATCH_ID, "offset": "1:00", "consent": "1", "audio": (buf, "craig.zip")}
    r = c.post(f"/teams/{tid}/comms", data=data, content_type="multipart/form-data")
    assert r.status_code == 302
    page = c.get(r.headers["Location"]).data.decode()
    assert "Who said what" in page and "<b translate=\"no\">adv1ce:</b> push B main now" in page and "Mate:" in page
    cdir = app.extensions["nexus"]["stats"].team_dir(tid) / "comms"
    d = json.loads(next(cdir.glob("*.json")).read_text())
    assert d["speakers_n"] == 2 and {x["who"] for x in d["speakers"]} == {"adv1ce", "Mate"}
    assert not list(cdir.glob("*-tracks")) and not list(cdir.glob("*.zip"))        # tracks and the zip are gone
    assert "Mate:" in c.get(f"/teams/{tid}/comms?q=one+down").data.decode()
    assert '.zip' in c.get(f"/teams/{tid}/comms").data.decode()


# ------------------------------------------------------------------------------------------------ the stage wrap-up
def _stage(end: dt.date) -> dict:
    s = end - dt.timedelta(days=20)
    return {"id": "TEST", "source": "test", "weeks": [{"week": 1, "map": "Bind", "starts": s.isoformat(), "ends": (s + dt.timedelta(days=4)).isoformat()},
                                                      {"week": 2, "map": "Lotus", "starts": (s + dt.timedelta(days=7)).isoformat(), "ends": (end - dt.timedelta(days=2)).isoformat()}],
            "playoffs": {"starts": (end - dt.timedelta(days=1)).isoformat(), "ends": end.isoformat(), "maps": []}}


def test_stage_players():
    sched = _stage(dt.date(2026, 12, 6))
    rows = [{"queue": "premier", "started_at": "2026-11-17T19:00:00Z", "won": True, "acs": 250, "kills": 20, "deaths": 10, "agent": "Jett"},
            {"queue": "premier", "started_at": "2026-12-01T19:00:00Z", "won": False, "acs": 150, "kills": 10, "deaths": 15, "agent": "Raze"},
            {"queue": "competitive", "started_at": "2026-12-01T19:00:00Z", "won": True, "acs": 400, "kills": 30, "deaths": 5},
            {"queue": "premier", "started_at": "2026-10-01T19:00:00Z", "won": True, "acs": 400}]
    p = season.players([("Ka", rows), ("Obi", [])], sched)
    assert p == [{"name": "Ka", "games": 2, "won": 1, "acs": 200, "kd": 1.2, "agent": "Jett"}]
    rv = {"won": 3, "lost": 1, "games": 4, "points": 300, "maps": [], "strats_best": [], "back": []}
    t = season.discord_text("Peek", rv, "TEST", p)
    assert "**Players:** Ka 200 ACS, 1.2 K/D (Jett, 2 games)" in t
    assert season.players([("Ka", rows)], None) == []


def test_stage_wrap_tick(app, monkeypatch):
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    ext = app.extensions["nexus"]
    pj = ext["premier"]
    today = dt.date.today()
    sched = _stage(today - dt.timedelta(days=2))
    monkeypatch.setattr(pj, "schedule_for", lambda t: sched)
    day = sched["weeks"][1]["starts"]
    monkeypatch.setattr(pj, "reviews", lambda tid_: [{"match_id": "m1", "started_at": day + "T19:00:00Z", "won": True, "map": "Lotus", "score": "13-9"}])
    posts = []
    import nexus.discord as nd
    monkeypatch.setattr(nd, "post", lambda url, content="", **k: posts.append(content))
    t = store.team(tid)
    store.update_team(tid, discord={**t.discord_info, "prep_url": "https://discord.com/api/webhooks/1/abc"})
    assert ext["stage_wrap_tick"](force=True) == [tid]
    assert "the Premier stage TEST" in posts[0] and "1–0 in 1 matches" in posts[0]
    assert ext["stage_wrap_tick"](force=True) == []                     # once per stage
    # switched off, or the stage long over: nothing
    store.set(f"stagewrap:{tid}:TEST", "")
    store.update_team(tid, discord={**store.team(tid).discord_info, "stage_wrap": False})
    assert ext["stage_wrap_tick"](force=True) == []
    store.update_team(tid, discord={**store.team(tid).discord_info, "stage_wrap": True})
    monkeypatch.setattr(pj, "schedule_for", lambda t: _stage(today - dt.timedelta(days=10)))
    assert ext["stage_wrap_tick"](force=True) == []
    page = c.get(f"/teams/{tid}/settings").data.decode()
    assert "Post the stage wrap-up" in page and 'name="stage_wrap"' in page


# ------------------------------------------------------------------------------------------------ the strat vote
def test_strat_vote(app, monkeypatch):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    s1 = store.create_strat(tid, me.id, "Lotus", "attack", "A split", {"steps": []})
    s2 = store.create_strat(tid, me.id, "Lotus", "attack", "B rush", {"steps": []})
    mate = make_user(app, c, "mate")
    store.add_team_access(tid, store.user_by_name("mate").id)
    page = c.get(f"/teams/{tid}/strats").data.decode()
    assert 'action="/teams/' + str(tid) + '/strats/vote"' in page and "Vote for a strat" in page
    c.post(f"/teams/{tid}/strats/vote", data={"sid": str(s1)})
    mate.post(f"/teams/{tid}/strats/vote", data={"sid": str(s2)})
    third = make_user(app, c, "third")
    store.add_team_access(tid, store.user_by_name("third").id)
    third.post(f"/teams/{tid}/strats/vote", data={"sid": str(s2)})
    ws = app.extensions["nexus"]["week_strat"](store.team(tid))
    assert ws["id"] == s2 and ws["voted"] == 2 and not ws["picked"]
    page = c.get(f"/teams/{tid}/strats").data.decode()
    assert "2 votes" in page and "B rush" in page
    third.post(f"/teams/{tid}/strats/vote", data={"sid": ""})            # taken back: 1 – 1, the first vote wins
    ws = app.extensions["nexus"]["week_strat"](store.team(tid))
    assert ws["id"] == s1 and ws["voted"] == 1
    c.post(f"/teams/{tid}/strats/week", data={"sid": str(s2)})           # a strat set by hand beats the vote
    ws = app.extensions["nexus"]["week_strat"](store.team(tid))
    assert ws["id"] == s2 and ws["picked"]
    assert c.post(f"/teams/{tid}/strats/vote", data={"sid": "999"}).status_code == 404
    assert make_user(app, c, "outsider").post(f"/teams/{tid}/strats/vote", data={"sid": str(s1)}).status_code == 404


# ------------------------------------------------------------------------------------------------ your week by email
def test_week_text():
    now = dt.datetime(2026, 12, 7, 9, 0, tzinfo=dt.timezone.utc)
    g = lambda days, won, acs: {"started_at": (now - dt.timedelta(days=days)).isoformat(), "won": won, "acs": acs, "kills": 15, "deaths": 15}   # noqa: E731
    rows = [g(1, True, 250), g(2, True, 230), g(3, False, 210)] + [g(10 + i, i % 2 == 0, 200) for i in range(8)]
    days = {(now - dt.timedelta(days=d)).date().isoformat(): ["aim"] for d in (0, 1, 2)}
    subj, body = wm.week_text("manuel", [{"name": "adv1ce", "pid": 3, "rows": rows, "days": days, "streak": {"now": 3, "best": 9},
                                           "letter": "Good week. " * 100}], now, "https://nexus.example")
    assert subj == "Your week in Nexus: 3 games"
    assert "Games: 3, 2 won (67 %) (+17 points on the 4 weeks before)" in body and "ACS 230 (+30 on the 4 weeks before)" in body
    assert "Usually 2.0 games a week" in body and "Practised on 3 of 7 days · streak 3 days (best 9)" in body
    assert "From the coach: Good week." in body and body.count("Good week.") < 100 and "https://nexus.example/profiles/3/progress" in body
    assert "Untick it there" in body
    assert wm.week_text("manuel", [{"name": "x", "rows": [g(20, True, 200)], "days": {}}], now) is None


def test_week_mail(app, monkeypatch):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    from nexus.web import mail, weekmail
    sent = []
    monkeypatch.setattr(mail, "send", lambda st, to, subject, body, timeout=15.0: sent.append((to, subject, body)))
    page = c.get("/account").data.decode()
    assert 'name="week_mail"' in page and "Email me my week on Mondays" in page
    c.post("/account", data={"display_name": "adv1ce#LFT", "email": "me@example.com", "week_mail": "1"})
    assert weekmail.wants(store.user(me.id))
    c.post("/account", data={"style": "classic"})                       # another part of the page keeps it
    assert weekmail.wants(store.user(me.id))
    store.set("smtp_host", "mail.example")
    store.set("smtp_from", "nexus@example.com")
    monday = dt.datetime(2026, 12, 7, 9, 0).astimezone()
    tick = app.extensions["nexus"]["week_mail_tick"]
    monkeypatch.setattr(weekmail.wm, "week_text", lambda user, players, now, site="", teams=None: ("Your week in Nexus", f"Hi {user}"))
    assert tick(monday) == [me.id] and sent[0][0] == "me@example.com"
    assert tick(monday + dt.timedelta(hours=2)) == []                    # once a week
    assert tick(monday + dt.timedelta(days=1)) == []                     # Mondays only
    assert tick(dt.datetime(2026, 12, 7, 6, 0).astimezone()) == []       # from 8:00
    r = c.post("/account/week-mail/test")
    assert r.status_code == 302 and len(sent) == 2
    c.post("/account", data={"display_name": "adv1ce#LFT", "email": "me@example.com"})
    assert not weekmail.wants(store.user(me.id))
    assert tick(monday + dt.timedelta(days=7)) == []                     # not ticked any more
