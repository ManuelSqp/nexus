"""5.62: the weekly focus when the model can't be reached (the owner hears it; after a few tries it's written from
the numbers), replay clips shared with the team, and the team's table for walking a strat's route."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import UID, _replay  # noqa: E402
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus.stats import weekly  # noqa: E402

WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 2000


def test_fallback_focus():
    f = weekly.fallback_focus({"last_2_weeks": {"kast": "61%", "deaths_traded": "20%", "kd": 0.8}})
    assert f["fallback"] and f["number_to_watch"]["metric_key"] == "kast" and f["number_to_watch"]["now"] == "61%"
    f = weekly.fallback_focus({"last_2_weeks": {"kast": "75%", "deaths_traded": "20%"}})
    assert f["number_to_watch"]["metric_key"] == "traded" and len(f["in_game"]) == 2
    f = weekly.fallback_focus({"last_2_weeks": {"kast": "75%", "kd": 1.3}, "findings": ["Ascent: you die first on A main"]})
    assert f["focus"] == "you die first on A main"
    assert weekly.fallback_focus({})["focus"] == "Keep your form"


def test_focus_without_model(app, monkeypatch):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    sr = app.extensions["nexus"]["stats"]
    me = store.user_by_name("manuel")
    pid = add_profile(c)
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])

    def no_model(*a, **k):
        raise RuntimeError("Ollama isn't reachable")
    monkeypatch.setattr(sr, "_llm", no_model)
    items = [{"pid": pid, "name": "adv1ce", "roles": [], "facts": {"last_2_weeks": {"kast": "60%"}}}]
    sr._focus("focus:x", tid, "2026-W50", items, "English", False)
    assert sr.read_focus(tid) is None or sr.read_focus(tid).get("week") != "2026-W50"
    box = store.inbox(me.id)
    assert box and box[0]["title"] == "Peek: weekly focus" and "Ollama isn't reachable" in box[0]["body"]
    sr._focus("focus:x", tid, "2026-W50", items, "English", False)
    assert len(store.inbox(me.id)) == 1                         # told once, not every hour
    sr._focus("focus:x", tid, "2026-W50", items, "English", False)      # the third try: from the numbers
    f = sr.read_focus(tid)
    assert f["week"] == "2026-W50" and f["players"][str(pid)]["fallback"] and f["players"][str(pid)]["number_to_watch"]["metric_key"] == "kast"
    assert "written from the numbers" in store.inbox(me.id)[0]["body"]
    assert "Written from the numbers" in c.get(f"/teams/{tid}/focus").data.decode()


def test_shared_clips(app, synthetic, monkeypatch):  # noqa: F811
    _replay(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    store = app.extensions["nexus"]["store"]
    page = c.get(f"/profiles/{pid}/replay/{UID}").data.decode()
    assert 'id="rv-clip-share"' in page and 'id="rv-clips"' in page
    base = f"/api/replay/{UID}/clips"
    assert c.get(f"{base}?pid={pid}").get_json()["clips"] == []
    assert c.post(f"{base}?pid={pid}&round=0&t=3", data=b"not a video").status_code == 400
    r = c.post(f"{base}?pid={pid}&round=1&t=12.5&note=look", data=WEBM)
    d = r.get_json()
    assert r.status_code == 200 and d["clip"]["round"] == 1 and d["clip"]["t"] == 12.5 and d["discord"] == ""
    got = c.get(d["clip"]["url"])
    assert got.status_code == 200 and got.data == WEBM and got.mimetype == "video/webm"
    # a teammate sees it, can't delete it; an outsider sees nothing
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])
    mate = make_user(app, c, "mate")
    store.add_team_access(tid, store.user_by_name("mate").id)
    clips = mate.get(f"{base}?pid={pid}").get_json()["clips"]
    assert len(clips) == 1 and not clips[0]["mine"]
    assert mate.delete(f"{base}/{clips[0]['id']}?pid={pid}").status_code == 403
    assert make_user(app, c, "outsider").get(f"{base}?pid={pid}").status_code == 404
    assert c.get(f"{base}/nope?pid={pid}").status_code == 404
    # to Discord: the team's clips channel
    posted = []
    import nexus.discord as nd
    monkeypatch.setattr(nd, "post_file", lambda url, content, filename, data, session=None, content_type="": posted.append((url, filename, content_type)))
    assert c.post(f"{base}?pid={pid}&round=0&t=1&discord=1", data=WEBM).get_json()["discord"].startswith("No team")
    store.update_team(tid, discord={"clips_url": "https://discord.com/api/webhooks/1/abc"})
    assert c.post(f"{base}?pid={pid}&round=0&t=1&discord=1", data=WEBM).get_json()["discord"] == "ok"
    assert posted[0][0].endswith("/abc") and posted[0][1] == "nexus-r1.webm" and posted[0][2] == "video/webm"
    assert c.delete(f"{base}/{clips[0]['id']}?pid={pid}").get_json()["ok"]
    assert len(c.get(f"{base}?pid={pid}").get_json()["clips"]) == 2


def test_walk_table(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    sid = store.create_strat(tid, me.id, "Lotus", "attack", "A split", {"steps": []})
    page = c.get(f"/teams/{tid}/strats/{sid}/3d").data.decode()
    assert f"/api/teams/{tid}/strats/{sid}/walks" in page and 'id="s3-walks"' in page
    url = f"/api/teams/{tid}/strats/{sid}/walks"
    assert c.get(url).get_json()["table"] == []
    c.post(url, json={"agent": "Jett", "t": 12.0, "ideal": 10.0, "avg": 1.0, "max": 3.0})
    c.post(url, json={"agent": "Jett", "t": 11.0, "ideal": 10.0, "avg": 2.5, "max": 6.0})     # faster but further off: not better
    mate = make_user(app, c, "mate")
    store.add_team_access(tid, store.user_by_name("mate").id)
    d = mate.post(url, json={"agent": "Jett", "t": 10.5, "ideal": 10.0, "avg": 0.5, "max": 1.0}).get_json()
    rows = d["table"][0]["rows"]
    assert [r["who"] for r in rows] == ["mate", "manuel"] and rows[1]["t"] == 12.0 and rows[1]["tries"] == 2 and rows[0]["me"]
    assert c.post(url, json={"agent": "Jett", "t": -1, "ideal": 1, "avg": 0, "max": 0}).status_code == 400
    assert c.post(url, json={"agent": ""}).status_code == 400
    assert make_user(app, c, "outsider").get(url).status_code == 404
