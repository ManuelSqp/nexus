"""5.50: the daily challenge's gun of the day, streak and last days' winners, its Discord post and the push when a
teammate beats you; range sessions kept to watch again from above (also a teammate's), where you die on a map,
challenge codes for a friend, the challenge on the aim board and in the monthly report."""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import _replay  # noqa: E402
from test_game_files import _game_app  # noqa: E402
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus.stats import drills as dr  # noqa: E402
from nexus.stats import monthly  # noqa: E402

ROOT = Path(__file__).parents[2]


def boot_of(page: str) -> dict:
    return json.loads(page.split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])


REPLAY = {"map": "Testmap", "me": [[0, 1, 2, 0.1, 0], [0.25, 1.5, 2, 0.2, 0], [0.5, 2, 2.5, 0.3, 0]],
          "foes": {"1.00": [[0.25, 5, 5], [0.5, 5.5, 5]]},
          "marks": [{"k": "kill", "x": 5, "z": 5, "t": 0.5}, {"k": "death", "x": 2, "z": 2.5, "t": 0.6}]}


def test_gun_streak_and_replays(tmp_path):
    mon = datetime.date(2026, 12, 7)
    assert [dr.daily(["A"], mon + datetime.timedelta(days=i))["gun"] for i in range(7)] == list(dr.DAILY_GUNS)
    assert all(g in dr.GUNS for g in dr.DAILY_GUNS)
    at = lambda d: datetime.datetime.combine(d, datetime.time(20)).timestamp()  # noqa: E731
    today = datetime.date(2026, 12, 6)
    runs = [{"at": at(today - datetime.timedelta(days=i))} for i in (1, 2, 3, 5)]
    assert dr.daily_streak(runs, today) == 3                        # not yet today: up to yesterday
    assert dr.daily_streak(runs + [{"at": at(today)}], today) == 4
    assert dr.daily_streak([], today) == 0
    rep = dr.clean_replay({**REPLAY, "me": REPLAY["me"] + [["x", 1, 2, 3, 4]], "foes": {"a": [[1, "b", 2]]}})
    assert len(rep["me"]) == 3 and rep["foes"] == {} and len(rep["marks"]) == 2 and rep["map"] == "Testmap"
    assert dr.clean_replay({"me": [[0, 1, 2, 3, 4]]}) is None and dr.clean_replay("x") is None
    for i in range(dr.REPLAY_KEEP + 3):
        dr.save_replay(tmp_path, 1000 + i, dr.clean_replay(REPLAY), "r-0123456789", kills=i, deaths=1)
    ls = dr.list_replays(tmp_path)
    assert len(ls) == dr.REPLAY_KEEP and ls[0]["id"] == str(1000 + dr.REPLAY_KEEP + 2) and ls[0]["kills"] == dr.REPLAY_KEEP + 2
    assert dr.list_replays(tmp_path, "Nowhere") == []
    assert dr.read_replay(tmp_path, "../x") is None and dr.read_replay(tmp_path, "1000") is None
    assert dr.read_replay(tmp_path, ls[0]["id"])["marks"][1]["k"] == "death"
    assert len(dr.range_marks(tmp_path, "Testmap")) == 2 * dr.REPLAY_KEEP


def test_daily_board_replays_push_and_discord(app, synthetic, monkeypatch):
    _replay(app, synthetic)
    _game_app(app, synthetic)
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Mate", "#EU1")
    mate = make_user(app, a, "mate")
    uid_mate = store.user_by_name("mate").id
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "user_id": me.id},
                                    {"pid": pb, "kind": "starter", "user_id": uid_mate}],
                      discord={"focus_url": "https://discord.com/api/webhooks/1/x"})
    store.add_team_access(tid, uid_mate)
    dy = dr.daily(["Testmap"], datetime.date.today())
    b = boot_of(a.get(f"/profiles/{pb}/aim/daily").data.decode())
    # Mate plays first (saved by the owner, who can edit every player of his)
    assert a.post(b["runs_api"], json={"kind": "range", "reps": [0.5], "detail": {"kills": 1, "deaths": 2}, "replay": REPLAY}).status_code == 200
    b = boot_of(a.get(f"/profiles/{pa}/aim/daily").data.decode())
    assert b["gun"]["name"] == dy["gun"] and b["replays"] == []          # nothing of yours on this map yet
    r = a.post(b["runs_api"], json={"kind": "range", "reps": [0.4, 0.6, 0.8], "detail": {"kills": 3, "deaths": 0}, "replay": REPLAY})
    assert r.status_code == 200
    inbox = store.inbox(uid_mate)
    assert inbox and inbox[0]["title"] == "adv1ce beat your score today" and "3 kills against your 1" in inbox[0]["body"]
    a.post(b["runs_api"], json={"kind": "range", "reps": [0.4, 0.6, 0.8, 0.9], "detail": {"kills": 4, "deaths": 0}})
    assert len(store.inbox(uid_mate)) == 1                              # once a day
    page = a.get(f"/profiles/{pa}/aim/maps").data.decode()
    sec = page.split('id="am-daily"', 1)[1].split("</section>", 1)[0]
    assert sec.index(">adv1ce<") < sec.index(">Mate<") and "Watch from above" in sec and dy["gun"] in sec
    assert "1 days in a row" in sec and "challenge code" in sec
    watch = sec.split('href="', 2)[2].split('"', 1)[0].replace("&amp;", "&")
    assert f"watch={pb}-" in watch
    b = boot_of(a.get(watch).data.decode())
    assert b["watch_run"]["name"] == "Mate"
    rep = a.get(b["watch_run"]["url"]).get_json()
    assert rep["me"][0] == [0, 1, 2, 0.1, 0] and rep["kills"] == 1
    b = boot_of(a.get(f"/profiles/{pa}/aim/daily").data.decode())
    assert len(b["replays"]) == 1 and b["replays"][0]["kills"] == 3 and len(b["deaths_all"]) == 2
    # strangers can't watch
    s = make_user(app, a, "stranger")
    assert s.get(b["replays"][0]["url"]).status_code == 404
    # the teammate sees it from his side
    assert mate.get(f"/teams/{tid}/aimboard").status_code == 200
    ab = a.get(f"/teams/{tid}/aimboard").data.decode().split('id="ab-daily"', 1)[1].split("</section>", 1)[0]
    assert ">adv1ce<" in ab and "<td>4</td><td>0</td>" in ab
    # the evening post
    posted = []
    import nexus.discord as nd
    monkeypatch.setattr(nd, "post", lambda url, content="", **k: posted.append((url, content)))
    tick = app.extensions["nexus"]["daily_tick"]
    with app.test_request_context():
        assert tick(datetime.datetime.combine(datetime.date.today(), datetime.time(20))) == []
        assert tick(datetime.datetime.combine(datetime.date.today(), datetime.time(22))) == [tid]
        assert tick(datetime.datetime.combine(datetime.date.today(), datetime.time(23))) == []     # once
    assert "Today's range challenge" in posted[0][1] and "🥇 **adv1ce**: 4 kills" in posted[0][1]


def test_challenge_codes(app, synthetic):
    _replay(app, synthetic)
    _game_app(app, synthetic)
    a = setup_admin(app)
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Mate", "#EU1")
    b = boot_of(a.get(f"/profiles/{pa}/aim/range/testmap?bots=2&roles=peek,rush&secs=60&gun=Sheriff&strict=1").data.decode())
    seed = b["opts"]["seed"]
    assert seed > 0 and b["range_opts"]["gun"] == "Sheriff" and b["challenge_api"]
    r = a.post(b["challenge_api"], json={"map": "Testmap", "seed": seed, "opts": b["range_opts"]})
    code = r.get_json()["code"]
    assert len(code) == 6 and set(code) <= set(dr.CHALLENGE_ALPHABET) and r.get_json()["url"].endswith(f"/aim/challenge/{code}")
    assert a.post(b["challenge_api"], json={"map": "Nowhere", "seed": 5}).status_code == 400
    assert a.get(f"/profiles/{pb}/aim/challenge?code={code.lower()}").headers["Location"].endswith(f"/aim/challenge/{code}")
    assert a.get(f"/profiles/{pb}/aim/challenge?code=ZZZZZZ").headers["Location"].endswith("#am-range")
    assert a.get(f"/profiles/{pb}/aim/challenge/ZZZZZZ").status_code == 404
    c = boot_of(a.get(f"/profiles/{pb}/aim/challenge/{code}").data.decode())
    assert c["opts"]["seed"] == seed and c["opts"]["bots"] == 2 and c["opts"]["roles"] == ["peek", "rush"] and c["opts"]["strict"] is True
    assert c["gun"]["name"] == "Sheriff" and c["drill"]["id"] == dr.challenge_id(code) and c["challenge"]["by"] == "adv1ce"
    for pid, kills in ((pb, 5), (pa, 3), (pb, 2)):
        cc = boot_of(a.get(f"/profiles/{pid}/aim/challenge/{code}").data.decode())
        a.post(cc["runs_api"], json={"kind": "range", "reps": [0.5] * kills, "detail": {"kills": kills, "deaths": 1}, "challenge": code})
    c = boot_of(a.get(f"/profiles/{pa}/aim/challenge/{code}").data.decode())
    assert [(x["name"], x["kills"]) for x in c["challenge"]["scores"]] == [("Mate", 5), ("adv1ce", 3)]     # best each


def test_monthly_counts_the_daily():
    at = datetime.datetime(2026, 11, 10, 20).timestamp()
    days = monthly.practice_days([], {dr.DAILY_ID: [{"at": at}], "r-0123456789": [{"at": at + 86400}]}, [], [], [])
    assert days["2026-11-10"] == {"drills", "daily"} and days["2026-11-11"] == {"drills"}
    rep = monthly.report(datetime.date(2026, 11, 1), [], [], {dr.DAILY_ID: [{"at": at, "reps": [1], "detail": {"kills": 7, "deaths": 2}},
                                                                            {"at": at + 3600, "reps": [1], "detail": {"kills": 4}}]},
                         days, today=datetime.date(2026, 11, 30))
    assert rep["daily"] == {"days": 1, "best": 7, "deaths": 2}
    assert any(k["k"] == "daily" for k in rep["practice"]["kinds"])


def test_script_and_texts():
    js = (ROOT / "nexus/web/static/drill.js").read_text()
    for x in ("function replayView(host, rec, marks, title)", "function rangeExtras()", "async function makeChallenge()",
              "function deathsView(host, marks)", "replay: {map: C.map, me: S.range.rec.me, foes: S.range.rec.foes, marks: S.range.marks}",
              "...(C.challenge ? {challenge: C.challenge.code} : {})"):
        assert x in js, x
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Challenge a friend", "Make a code", "Where you die on this map", "Your last sessions here", "Watch from above",
              "# days in a row", "The last days' winners", "A friend's challenge code", "Range challenge", "Daily range challenge"):
        assert k in de and "ß" not in de[k], k
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 50, 0)
