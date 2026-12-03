"""5.13: admin alerts for broken checks, the status link for dashboards, read-only share links, the Discord check-in
after a match, and the bot in German."""
from helpers import setup_admin
from test_discord_bot import CHAN, GUILD, KA, ROLE, _setup, signed

from nexus import discordbot as db
from nexus.web import alerts


def test_alerts(app):  # noqa: F811 (fixture)
    setup_admin(app)
    store = app.extensions["nexus"]["store"]
    ext = app.extensions["nexus"]
    state = {"v": "bad"}
    ext["health_checks"] = lambda: [{"key": "disk", "state": state["v"], "title": "Disk almost full", "detail": "2 GB left"},
                                    {"key": "henrik", "state": "ok", "title": "ok"}]
    admin = store.user_by_name("manuel").id
    assert alerts.tick(app, store) == []                               # once could be a blip
    assert alerts.tick(app, store) == [("disk", "broken")]
    assert alerts.tick(app, store) == []                               # never twice
    assert any("Disk almost full" in (n.get("title") or "") for n in store.inbox(admin, 20))
    state["v"] = "ok"
    assert alerts.tick(app, store) == [("disk", "fixed")]
    assert alerts.tick(app, store) == []
    c = app.test_client()
    c.post("/login", data={"username": "manuel", "password": "admin-pass-123"})
    assert "Tell the admins when something breaks" in c.get("/admin/health").data.decode()
    c.post("/admin/health/alerts", data={})
    state["v"] = "bad"
    assert store.get("alerts_on") == "0" and alerts.tick(app, store) == [] and alerts.tick(app, store) == []


def test_status_link_and_share_links(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    assert "Status for a dashboard" in c.get(f"/teams/{tid}/settings").data.decode()
    c.post(f"/teams/{tid}/status-link")
    tok = store.team(tid).sync_info["status_token"]
    anon = app.test_client()
    r = anon.get(f"/teams/{tid}/status/{tok}.json")
    assert r.status_code == 200 and r.get_json()["team"] == store.team(tid).name and "next" in r.get_json()
    assert anon.get(f"/teams/{tid}/status/nope.json").status_code == 404
    c.post(f"/teams/{tid}/status-link", data={"stop": "1"})
    assert anon.get(f"/teams/{tid}/status/{tok}.json").status_code == 404
    uid = store.user_by_name("manuel").id
    sid = store.create_strat(tid, uid, "Lotus", "attack", "A split", {"steps": [{"name": "Go", "call": "Fast A"}],
                                                                      "jobs": {"Jett": "Dash in"}, "notes": "Smokes first"})
    store.create_strat(tid, uid, "Lotus", "defense", "vs Foes: their hit", {"steps": [{"call": "Stack B"}]})
    page = c.get(f"/teams/{tid}/settings").data.decode()
    assert "Share links" in page and "The prep against a team" in page
    c.post(f"/teams/{tid}/share", data={"kind": "strat", "ref": str(sid)})
    c.post(f"/teams/{tid}/share", data={"kind": "prep", "ref": "Foes"})
    from nexus.web.sharelinks import links
    ls = links(store, tid)
    assert {x["kind"] for x in ls} == {"strat", "prep"}
    strat = next(x for x in ls if x["kind"] == "strat")
    r = anon.get(f"/s/{strat['token']}")
    body = r.data.decode()
    assert r.status_code == 200 and "A split" in body and "Fast A" in body and "Dash in" in body and "Smokes first" in body
    prep = next(x for x in ls if x["kind"] == "prep")
    assert "Stack B" in anon.get(f"/s/{prep['token']}").data.decode()
    c.post(f"/teams/{tid}/share/{strat['token']}/stop")
    assert anon.get(f"/s/{strat['token']}").status_code == 404 and anon.get("/s/nothing").status_code == 404
    assert c.post(f"/teams/{tid}/share", data={"kind": "map", "ref": "Nowhere"}, follow_redirects=True).status_code == 200
    assert len(links(store, tid)) == 1


def test_checkin_and_german(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store, tid, pids, sent = _setup(app, c, monkeypatch)
    t = store.team(tid)
    store.update_team(tid, members=[dict(m, discord_id=KA) if m["pid"] == pids[0] else m for m in t.member_list])
    msg = db.checkin_message("Squad", tid, "2026-12-05", "Match Sat")
    cid = msg["components"][0]["components"][2]["custom_id"]
    assert db.parse_checkin(cid) == (tid, "2026-12-05", "comms", 3) and db.parse_checkin("ci:1:x:comms:3") is None
    base = {"guild_id": GUILD, "channel_id": CHAN, "member": {"user": {"id": KA}, "roles": [ROLE]}}
    r = signed(c, {**base, "type": 3, "data": {"custom_id": cid}}).get_json()
    assert "comms 3" in r["data"]["content"] and r["data"]["flags"] == 64
    r = signed(c, {**base, "type": 3, "data": {"custom_id": f"ci:{tid}:2026-12-05:mood:5"}}).get_json()
    from nexus.stats import checkins as ck
    saved = ck.load(app.extensions["nexus"]["stats"].team_dir(tid))["day:2026-12-05"][str(pids[0])]
    assert saved["comms"] == 3 and saved["mood"] == 5
    stranger = {**base, "member": {"user": {"id": "999999999999999990"}, "roles": [ROLE]}}
    assert "/me" in signed(c, {**stranger, "type": 3, "data": {"custom_id": cid}}).get_json()["data"]["content"]
    # German
    c.post(f"/teams/{tid}/discord/bot", data={"guild_id": GUILD, "channel_id": CHAN, "role_id": ROLE, "bot_lang": "de",
                                              "checkin_ask": "1"})
    info = store.team(tid).discord_info
    assert info["bot_lang"] == "de" and info["checkin_ask"]
    r = signed(c, {**base, "type": 2, "data": {"name": "availability"}}).get_json()
    assert "wer kann spielen?" in r["data"]["content"]
    labels = [b["label"] for b in r["data"]["components"][0]["components"]]
    assert "Ja" in labels and "Vielleicht" in labels
    loc = db.localize({"content": "**Squad: who can play?**", "components": [{"type": 1, "components": [
        {"type": 2, "label": "Yes"}, {"type": 3, "placeholder": "Which player are you?", "options": [{"label": "Ka", "value": "1"}]}]}]},
        lambda s: {"Squad: who can play?": "X", "Yes": "Ja", "Which player are you?": "W"}.get(s, s))
    assert loc["content"] == "**X**" and loc["components"][0]["components"][0]["label"] == "Ja"
    assert loc["components"][0]["components"][1]["placeholder"] == "W"
    # the tick posts once after a match day (nothing to post without a match day in the window here)
    assert isinstance(app.extensions["nexus"]["discord_checkin_tick"](), list)
