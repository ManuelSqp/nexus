"""4.92: notifications. The team's own reminders (any number, any time, Discord and/or the app, with the link to
availability), each player's usual days, the bell (every notification kept per person), and the Nexus app's Windows
notifications (it asks the bell)."""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import premier_schedule as ps  # noqa: E402
from nexus.stats import reminders as rm  # noqa: E402
from nexus.web import availability as av  # noqa: E402
from nexus.web import push  # noqa: E402

ROOT = Path(__file__).parent.parent
COL = {"day": "2026-12-05", "date": "2026-12-05", "label": "Sat 05.12.", "kind": "match", "what": "Match",
       "time": "20:00", "map": "Lotus", "ours": True, "title": ""}


def test_reminder_rules():
    now = datetime.datetime(2026, 12, 1, 12, 0)
    r = rm.clean({"on": ["match", "nope"], "to": ["discord"], "mode": "before", "amount": "2", "unit": "d",
                  "who": "unanswered", "text": "  warm  up  "}, now)
    assert r["on"] == ["match"] and r["amount"] == 2 and r["text"] == "warm up" and r["created"] == "2026-12-01T12:00:00"
    assert rm.clean({"on": ["match"], "to": []}) is None and rm.clean({"on": [], "to": ["app"]}) is None
    r["id"] = "ab12cd34"
    assert rm.fire_at(r, COL) == datetime.datetime(2026, 12, 3, 20, 0)
    at = {**rm.clean({"on": ["match"], "to": ["app"], "mode": "at", "days": "1", "at": "18:30"}, now), "id": "x"}
    assert rm.fire_at(at, COL) == datetime.datetime(2026, 12, 4, 18, 30)
    assert rm.describe(r) == "2 days before · Matches · to those who haven't answered · Discord"
    assert rm.when_text(at) == "The day before at 18:30" and rm.when_text({"mode": "before", "amount": 1, "unit": "h"}) == "1 hour before"
    # due: after its time, before the start, once; never for times before it was made
    assert rm.due([r], [COL], datetime.datetime(2026, 12, 3, 19, 59), {}) == []
    assert rm.due([r], [COL], datetime.datetime(2026, 12, 3, 20, 1), {}) == [(r, COL)]
    assert rm.due([r], [COL], datetime.datetime(2026, 12, 3, 20, 1), {rm.key(r, COL): "2026-12-03"}) == []
    assert rm.due([r], [COL], datetime.datetime(2026, 12, 5, 20, 0), {}) == []
    late = {**r, "created": "2026-12-04T09:00:00"}
    assert rm.due([late], [COL], datetime.datetime(2026, 12, 4, 10, 0), {}) == []
    assert rm.due([{**r, "off": True}], [COL], datetime.datetime(2026, 12, 3, 20, 1), {}) == []
    assert rm.due([r], [{**COL, "ours": False}], datetime.datetime(2026, 12, 3, 20, 1), {}) == []
    assert rm.prune({"a": "2026-10-01", "b": "2026-11-20"}, datetime.date(2026, 12, 1)) == {"b": "2026-11-20"}
    # the messages: who, the link, your line
    s = {"unknown": [{"pid": 1, "name": "Ka"}, {"pid": 2, "name": "Obi"}], "yes": [], "maybe": []}
    people = rm.who_of(r, s, [])
    text, ping = rm.discord_text(r, COL, s, people, {1: "123456789012345678"}, "Squad", "https://n.example/x?w=1", "0/5 confirmed")
    assert "⏰ **Squad: Match Sat 05.12. 20:00** on **Lotus**" in text and "warm up" in text
    assert "**No answer yet:** <@123456789012345678>, Obi" in text and "Mark it here: https://n.example/x?w=1" in text
    assert ping == ["123456789012345678"]
    assert rm.app_text({**r, "text": ""}, COL, "Squad")[1].startswith("Can you play?")
    assert rm.week_offset(COL, datetime.date(2026, 11, 30)) == 0 and rm.week_offset(COL, datetime.date(2026, 11, 29)) == 1


def test_usual_marks():
    members = [{"pid": 1, "name": "Ka"}, {"pid": 2, "name": "Obi"}]
    days = [{"day": "2026-12-03", "date": "2026-12-03"}, {"day": "2026-12-03#e0a1b2c3", "date": "2026-12-03"}]
    marks = {(2, "2026-12-03"): {"state": "no", "note": ""}}
    got = av.usual_marks(marks, {"1": {"3": "yes"}, "2": {"3": "yes"}}, members, days)
    assert got[(1, "2026-12-03")] == {"state": "yes", "note": "", "usual": True}
    assert got[(1, "2026-12-03#e0a1b2c3")]["usual"] and got[(2, "2026-12-03")]["state"] == "no"
    s = av.day_summary(days[0], members, got, [], {})
    assert s["usual"] == [1] and [m["name"] for m in s["yes"]] == ["Ka"] and not s["unknown"]


def _team(app, monkeypatch):  # noqa: F811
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
    info["brief"] = {"days": list(range(7)), "time": "23:59"}
    store.update_team(tid, sync=info)
    return c, store, uid, tid, pids


def test_reminders_and_bell(app, monkeypatch):  # noqa: F811
    c, store, uid, tid, pids = _team(app, monkeypatch)
    base = f"/teams/{tid}/premier/availability"
    page = c.get(base).data.decode()
    assert 'id="reminders"' in page and "Quick start" in page and 'id="usual"' in page
    # my usual days: Ka (me) yes every day -> faded cells, not "no answer"
    r = c.post(base + "/usual", data={f"u_{i}": "yes" for i in range(7)})
    assert r.status_code == 302 and store.team(tid).sync_info["usual"] == {str(pids[0]): {str(i): "yes" for i in range(7)}}
    page = c.get(base).data.decode()
    assert "cell yes  usual" in page and "(usual day)" in page and "My usual days" in page
    # a preset, then my own one
    assert c.post(f"/teams/{tid}/premier/reminders", data={"preset": "0"}).status_code == 302
    r = c.post(f"/teams/{tid}/premier/reminders", data={"on": ["match"], "to": ["app"], "mode": "before", "amount": "30",
                                                         "unit": "m", "who": "all", "text": "Warm up!"})
    rems = store.team(tid).sync_info["reminders"]
    assert r.status_code == 302 and len(rems) == 2 and rems[1]["text"] == "Warm up!" and rems[1]["by"] == uid
    page = c.get(base).data.decode()
    assert "30 minutes before · Matches · to everyone · app" in page and "goes out" in page
    # send now: to everyone, into my bell (I'm Ka), with the link to availability
    r = c.post(f"/teams/{tid}/premier/reminders", data={"id": rems[1]["id"], "action": "now"}, follow_redirects=True)
    assert "1 in the app" in r.data.decode()
    box = store.inbox(uid)
    assert box[0]["title"].startswith("Squad: Match ") and box[0]["body"] == "Warm up!"
    assert box[0]["url"].startswith(f"/teams/{tid}/premier/availability?w=") and box[0]["kind"] == "reminder"
    # the bell: count on every page, the list, the API, reading
    assert store.inbox_unread(uid) == 1
    page = c.get("/").data.decode()
    assert 'data-bell-n >1<' in page or "data-bell-n >1</span>" in page
    d = c.get("/api/inbox").get_json()
    assert d["unread"] == 1 and d["items"][0]["url"].startswith(f"/teams/{tid}/")
    page = c.get("/inbox").data.decode()
    assert "Warm up!" in page and store.inbox_unread(uid) == 0
    r = c.get(f"/inbox/{box[0]['id']}")
    assert r.status_code == 302 and r.headers["Location"].startswith(f"/teams/{tid}/premier/availability")
    # switched off under Account: neither bell nor push
    store.update_user(uid, prefs=json.dumps({"notify": {"reminder": False}}))
    assert push.send(store, uid, "x", "y", kind="reminder") == 0 and len(store.inbox(uid)) == 1
    # pause, remove (only the owner or who added it)
    c.post(f"/teams/{tid}/premier/reminders", data={"id": rems[0]["id"], "action": "toggle"})
    assert store.team(tid).sync_info["reminders"][0]["off"] is True
    c.post(f"/teams/{tid}/premier/reminders", data={"id": rems[0]["id"], "action": "delete"})
    assert [x["id"] for x in store.team(tid).sync_info["reminders"]] == [rems[1]["id"]]


def test_tick(app, monkeypatch):  # noqa: F811
    c, store, uid, tid, pids = _team(app, monkeypatch)
    sent = []
    import nexus.discord as dc
    monkeypatch.setattr(dc, "post", lambda url, text, mentions=None, **kw: sent.append((text, mentions)))
    store.update_team(tid, discord={"prep_url": "https://discord.com/api/webhooks/1/x"})
    store.set("site_url", "https://n.example")
    info = store.team(tid).sync_info
    info["reminders"] = [{"id": "aaaa1111", "on": ["match"], "mode": "before", "amount": 1, "unit": "d", "who": "unanswered",
                          "to": ["discord", "app"], "text": "", "off": False, "created": "2000-01-01T00:00:00", "by": uid}]
    store.update_team(tid, sync=info)
    tick = app.extensions["nexus"]["reminders_tick"]
    # today's match at 23:59: a day before has passed, the match hasn't started -> once
    now = datetime.datetime.combine(datetime.date.today(), datetime.time(0, 5))
    got = tick(now)
    today = datetime.date.today().isoformat()
    assert f"aaaa1111|{today}" in got
    assert tick(now) == []
    assert f"aaaa1111|{today}" in store.team(tid).sync_info["reminders_sent"]
    assert any("No answer yet" in tx and f"https://n.example/teams/{tid}/premier/availability?w=0" in tx for tx, _ in sent)
    assert store.inbox(uid)[0]["body"].startswith("Can you play?")


def test_app_inbox(app):  # noqa: F811
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    uid = store.user_by_name("manuel").id
    for i in range(3):
        store.add_inbox(uid, f"N{i}", "b", "/x", "match")
    token = store.add_device(uid, "PC")
    h = {"Authorization": f"Bearer {token}"}
    d = c.get("/api/companion/inbox?after=0", headers=h).get_json()
    assert [x["title"] for x in d["items"]] == ["N0", "N1", "N2"] and d["latest"] == d["items"][-1]["id"]
    assert d["items"][0]["link"].endswith("/x")
    assert c.get(f"/api/companion/inbox?after={d['latest']}", headers=h).get_json()["items"] == []
    assert c.get("/api/companion/inbox").status_code == 401
    # links stay inside Nexus
    store.add_inbox(uid, "evil", "", "https://evil.example/", "")
    assert c.get("/api/inbox").get_json()["items"][0]["url"] == "/"
    # only the newest 200 are kept
    store.INBOX_KEEP = 5
    for i in range(8):
        store.add_inbox(uid, f"M{i}")
    assert len(store.inbox(uid, limit=50)) == 5


def test_desktop():
    sys.path.insert(0, str(ROOT / "desktop"))
    from nexus_desktop import app as dapp
    from nexus_desktop import config
    assert "notify" in dapp.SWITCHES and config.Settings().notify is True and config.Settings().inbox_after == 0
    assert dapp.notice_text([{"title": "A", "body": "b"}]) == ("A", "b")
    t, b = dapp.notice_text([{"title": f"T{i}"} for i in range(6)])
    assert t == "Nexus: 6 new notifications" and b.endswith("…and 2 more") and "T5" in b

    class FakeApi:
        token = "x"

        def __init__(self, items, latest):
            self.items, self.latest, self.asked = items, latest, []

        def inbox(self, after):
            self.asked.append(after)
            return {"items": self.items, "latest": self.latest}

    a = dapp.App.__new__(dapp.App)
    a.s = config.Settings()
    shown = []
    a.notify = lambda title, body: shown.append((title, body))
    saved = []
    orig = config.save
    config.save = lambda s: saved.append(s.inbox_after)
    try:
        a.api = FakeApi([{"id": 7, "title": "old"}], 7)
        assert a.check_inbox() == 0 and a.s.inbox_after == 7 and not shown      # first time: nothing old pops up
        a.api = FakeApi([{"id": 8, "title": "Match day", "body": "Lotus"}], 8)
        assert a.check_inbox() == 1 and shown == [("Match day", "Lotus")] and a.api.asked == [7]
        a.s.notify = False
        assert a.check_inbox() == 0
    finally:
        config.save = orig


def test_pages_and_version():
    tpl = (ROOT / "nexus/web/templates/account.html").read_text()
    assert "window.pywebview" in tpl and "Windows notifications" in tpl
    assert "data-bell" in (ROOT / "nexus/web/templates/base.html").read_text()
    assert 'data-key="notify"' in (ROOT / "nexus/web/templates/this_pc.html").read_text()
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 92, 0)
