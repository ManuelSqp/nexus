"""4.98: Discord. The Discord app (bot): signed interactions, /next /availability /strat /prep, Yes / Maybe / No
buttons that save for whoever pressed them, reminders and the match-day ping through the bot with buttons, the team's
role for "everyone"; boards prepared against every scouted team ahead of time, sent to Discord."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_scouting_plan import scouted  # noqa: E402
from helpers import _premier_team, add_profile, setup_admin  # noqa: E402,F401

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from nexus import discordbot as db  # noqa: E402

KEY = Ed25519PrivateKey.generate()
PUB = KEY.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
GUILD, CHAN, ROLE, KA = "111111111111111111", "222222222222222222", "333333333333333333", "444444444444444444"


def signed(c, body: dict, ts: str = "1700000000", bad: bool = False):
    raw = json.dumps(body).encode()
    sig = KEY.sign(ts.encode() + raw).hex()
    if bad:
        sig = "00" * 64
    return c.post("/api/discord/interactions", data=raw, content_type="application/json",
                  headers={"X-Signature-Ed25519": sig, "X-Signature-Timestamp": ts})


def test_pure():
    raw = b'{"type":1}'
    assert db.verify(PUB, KEY.sign(b"5" + raw).hex(), "5", raw) and not db.verify(PUB, KEY.sign(b"6" + raw).hex(), "5", raw)
    assert not db.verify("zz", "00", "5", raw)
    row = db.buttons(3, "2026-12-05", "Match Sat", "https://n.example")
    assert [b.get("label") for b in row["components"]] == ["Match Sat", "Yes", "Maybe", "No", "Nexus"]
    assert row["components"][1]["custom_id"] == "av:3:2026-12-05:yes" and row["components"][0]["disabled"]
    assert db.parse_button("av:3:2026-12-05#ea1b2c3d4:no") == (3, "2026-12-05#ea1b2c3d4", "no")
    assert db.parse_button("av:3:2026-12-05:sure") is None and db.parse_button("av:x:2026-12-05:yes") is None
    s = {"what": "Match", "label": "Sat 05.12.", "time": "20:00", "map": "Lotus", "yes": [{"name": "Ka"}], "maybe": [],
         "no": [{"name": "Obi"}], "unknown": [{"name": "Rico"}]}
    assert db.day_line(s) == "**Match Sat 05.12. 20:00** on Lotus · 1/5 · ✓ Ka · ✗ Obi · – Rico"
    assert db.snowflake(" 111111111111111111 ") == GUILD and db.snowflake("abc") == ""
    assert db.role_ping(ROLE) == f"<@&{ROLE}>" and db.role_ping("x") == ""
    assert {c["name"] for c in db.COMMANDS} == {"next", "availability", "strat", "prep", "me", "today", "vote", "stats", "lineup"}
    t = db.prep_text("Rivals", [{"id": 4, "name": "vs RV: their hit", "map": "Ascent", "side": "defense", "team_id": "x", "tid": 2}], "https://n")
    assert "Prepared against Rivals" in t and "https://n/teams/2/strats/4" in t


def _setup(app, c, monkeypatch):  # noqa: F811
    store = app.extensions["nexus"]["store"]
    tid = _premier_team(app, c, monkeypatch)
    store.set("discord_app_id", "555555555555555555")
    store.set("discord_public_key", PUB)
    store.set("discord_bot_token", "tok")
    store.set("site_url", "https://n.example")
    store.update_team(tid, discord={"guild_id": GUILD, "channel_id": CHAN, "role_id": ROLE})
    t = store.team(tid)
    members = [m["pid"] for m in t.member_list]
    import nexus.web.discordbot as wdb
    sent = []

    class R:
        status_code = 200

        def json(self):
            return {}
    monkeypatch.setattr(wdb.requests, "request", lambda method, url, json=None, **kw: sent.append((method, url, json)) or R())
    return store, tid, members, sent


def test_interactions(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store, tid, pids, sent = _setup(app, c, monkeypatch)
    ext = app.extensions["nexus"]
    assert signed(c, {"type": 1}, bad=True).status_code == 401
    assert signed(c, {"type": 1}).get_json() == {"type": 1}
    # a member with a Discord ID (the availability page's Discord IDs)
    t = store.team(tid)
    mem = [dict(m, discord_id=KA) if m["pid"] == pids[0] else m for m in t.member_list]
    store.update_team(tid, members=mem)
    members, _ = ext["avail_members"](store.team(tid))
    assert any(m.get("discord_id") == KA for m in members)
    base = {"guild_id": GUILD, "channel_id": CHAN, "member": {"user": {"id": KA}}}
    r = signed(c, {**base, "type": 2, "data": {"name": "availability"}}).get_json()
    assert r["type"] == 4 and r["data"]["components"] and "who can play?" in r["data"]["content"]
    btn = r["data"]["components"][0]["components"][1]
    assert btn["label"] == "Yes" and btn["custom_id"].startswith(f"av:{tid}:")
    day = btn["custom_id"].split(":")[2]
    r = signed(c, {**base, "type": 3, "data": {"custom_id": btn["custom_id"]},
                   "message": {"content": "📅 head\nold", "components": r["data"]["components"]}}).get_json()
    assert r["type"] == 7 and r["data"]["content"].startswith("📅 head") and "✓ " in r["data"]["content"]
    # freeze: the command and the button press show up in Settings › Usage
    ext["usage_flush"](force=True)
    used = list(json.loads(store.get("usage_counts")).values())[-1]
    assert used["discord:/availability"][0] >= 1 and used["discord:btn:availability"][0] >= 1
    assert "Discord /availability" in c.get("/settings/usage").data.decode()
    assert store.availability(tid, [day])[(pids[0], day)]["state"] == "yes"
    # someone Nexus doesn't know: told in private
    r = signed(c, {**base, "member": {"user": {"id": "999999999999999999"}}, "type": 3, "data": {"custom_id": btn["custom_id"]},
                   "message": {"content": "x", "components": []}}).get_json()
    assert r["data"]["flags"] == 64 and "Discord ID" in r["data"]["content"]
    # another server: not linked
    r = signed(c, {**base, "guild_id": "777777777777777777", "type": 2, "data": {"name": "next"}}).get_json()
    assert r["data"]["flags"] == 64 and "isn't linked" in r["data"]["content"]
    # /strat
    uid = store.user_by_name("manuel").id
    sid = store.create_strat(tid, uid, "Ascent", "attack", "A split", {"steps": [{"name": "Go", "call": "smokes at 1:20", "items": []}]})
    r = signed(c, {**base, "type": 2, "data": {"name": "strat", "options": [{"name": "name", "value": "split"}]}}).get_json()
    assert "**A split**" in r["data"]["content"] and "smokes at 1:20" in r["data"]["content"] and f"/strats/{sid}" in r["data"]["content"]
    # 5.67: /today: the 10 minutes, with a link to the linked player's Today page
    r = signed(c, {**base, "type": 2, "data": {"name": "today"}}).get_json()
    txt = r["data"]["content"]
    assert "today's 10 minutes" in txt and "Aim warm-up" in txt and f"/profiles/{pids[0]}/today" in txt
    # set up: the commands on the server, hello in the channel
    r = c.post(f"/teams/{tid}/discord/bot", data={"guild_id": GUILD, "channel_id": CHAN, "role_id": ROLE, "setup": "1"})
    assert r.status_code == 302
    assert any(m == "PUT" and u.endswith(f"/guilds/{GUILD}/commands") and len(j) == len(db.COMMANDS) for m, u, j in sent)
    assert any(m == "POST" and u.endswith(f"/channels/{CHAN}/messages") for m, u, j in sent)
    assert c.post(f"/teams/{tid}/discord/bot", data={"guild_id": "nope"}).status_code == 302
    assert store.team(tid).discord_info["guild_id"] == GUILD
    # ask in Discord: the next days with buttons
    sent.clear()
    c.post(f"/teams/{tid}/premier/availability/ask")
    msg = next(j for m, u, j in sent if u.endswith("/messages"))
    assert msg["components"] and msg["allowed_mentions"]["parse"] == []


def test_reminder_through_bot(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store, tid, pids, sent = _setup(app, c, monkeypatch)
    c.post(f"/teams/{tid}/premier/reminders", data={"on": ["match", "event", "team"], "to": ["discord"], "mode": "before",
                                                     "amount": "1", "unit": "h", "who": "all"})
    rem = store.team(tid).sync_info["reminders"][0]
    page = c.get(f"/teams/{tid}/premier/availability").data.decode()
    assert "Ask in Discord (with buttons)" in page
    r = c.post(f"/teams/{tid}/premier/reminders", data={"id": rem["id"], "action": "now"}, follow_redirects=True)
    msgs = [j for m, u, j in sent if u.endswith("/messages")]
    if msgs:                                     # something is coming up for the premier team in the fixture
        assert msgs[0]["content"].startswith(f"<@&{ROLE}>") and msgs[0]["allowed_mentions"]["roles"] == [ROLE]
        assert msgs[0]["components"][0]["components"][0]["label"] == "Yes"
    assert r.status_code == 200


def test_prepared(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store, tid, pids, sent = _setup(app, c, monkeypatch)
    sd = app.extensions["nexus"]["stats"].team_dir(tid) / "scout"
    sd.mkdir(parents=True, exist_ok=True)
    (sd / "t1.json").write_text(json.dumps(scouted()))
    (sd / "index.json").write_text(json.dumps({"teams": {"t1": {"name": "Rivals", "matches": 6}}}))
    ext = app.extensions["nexus"]
    assert ext["prep_all"](store.team(tid)) == 2
    assert ext["prep_all"](store.team(tid)) == 0                            # nothing twice
    boards = ext["prepared"](tid, "t1")
    assert len(boards) == 2 and all(b["auto"] and not b["edited"] for b in boards)
    page = c.get(f"/teams/{tid}/strats").data.decode()
    assert 'id="prepared"' in page and "Rivals #RV · 2" in page
    assert "vs RV: their hit</a>" not in page.split('id="prepared"')[1].split("</section>")[1]   # not in the map lists
    page = c.get(f"/teams/{tid}/strats?vs=t1").data.decode()
    assert "vs RV: their hit" in page.split('id="prepared"')[1].split("</section>")[0] and "Send to Discord" in page
    c.post(f"/teams/{tid}/strats/prepared", data={"action": "discord", "team_id": "t1"})
    msg = next(j for m, u, j in sent if u.endswith("/messages"))
    assert "Prepared against Rivals" in msg["content"] and f"/teams/{tid}/strats/" in msg["content"]
    c.post(f"/teams/{tid}/strats/prepared", data={"action": "redo", "team_id": "t1"})
    assert len(ext["prepared"](tid, "t1")) == 2
    c.post(f"/teams/{tid}/strats/prepared", data={"action": "auto"})
    assert store.team(tid).sync_info["prep_auto"] is False
    base = {"guild_id": GUILD, "channel_id": CHAN, "member": {"user": {"id": KA}}}
    r = signed(c, {**base, "type": 2, "data": {"name": "prep", "options": [{"name": "opponent", "value": "riv"}]}}).get_json()
    assert "Prepared against Rivals" in r["data"]["content"]
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 98, 0)


def test_vote(app, monkeypatch):  # noqa: F811 (fixture)
    """5.69: /vote: ban buttons per pool map, saved as the player's veto vote; /strat links the 3D view."""
    c = setup_admin(app)
    store, tid, pids, sent = _setup(app, c, monkeypatch)
    sd = app.extensions["nexus"]["stats"].team_dir(tid) / "scout"
    sd.mkdir(parents=True, exist_ok=True)
    (sd / "index.json").write_text(json.dumps({"teams": {"t1": {"id": "t1", "name": "Rivals", "tag": "RV", "maps": {"Ascent": [1, 2]}}}}))
    store.update_team(tid, maps=["Ascent", "Bind", "Haven"])
    t = store.team(tid)
    store.update_team(tid, members=[dict(m, discord_id=KA) if m["pid"] == pids[0] else m for m in t.member_list])
    base = {"guild_id": GUILD, "channel_id": CHAN, "member": {"user": {"id": KA}}}
    r = signed(c, {**base, "type": 2, "data": {"name": "vote", "options": [{"name": "opponent", "value": "nobody"}]}}).get_json()
    assert r["data"]["flags"] == 64
    r = signed(c, {**base, "type": 2, "data": {"name": "vote", "options": [{"name": "opponent", "value": "riv"}]}}).get_json()
    assert "Map bans against Rivals#RV" in r["data"]["content"]
    btns = [b for row in r["data"]["components"] for b in row["components"]]
    assert [b["custom_id"] for b in btns] == [f"vb:{tid}:t1:Ascent", f"vb:{tid}:t1:Bind", f"vb:{tid}:t1:Haven"]
    for m in ("Bind", "Haven", "Ascent"):                            # the third ban pushes the first out
        r = signed(c, {**base, "type": 3, "data": {"custom_id": f"vb:{tid}:t1:{m}"}, "message": {"content": "x"}}).get_json()
    assert r["type"] == 7 and "Haven: █ 1" in r["data"]["content"] and "Bind" not in r["data"]["content"].split("\n", 1)[1].split("<")[0]
    uid = store.profile(pids[0]).owner_id
    assert store.team(tid).sync_info["veto_votes"]["t1"]["votes"][str(uid)]["bans"] == ["Haven", "Ascent"]
    r = signed(c, {**base, "member": {"user": {"id": "999999999999999999"}}, "type": 3,
                   "data": {"custom_id": f"vb:{tid}:t1:Bind"}, "message": {"content": "x"}}).get_json()
    assert r["data"]["flags"] == 64 and "/me" in r["data"]["content"]
    assert db.toggle_ban(["A"], "A") == [] and db.parse_vote("vb:1:x/y:Ascent") is None
    sid = store.create_strat(tid, uid, "Ascent", "attack", "A split", {"steps": [{"name": "Go", "call": "go", "items": []}]})
    r = signed(c, {**base, "type": 2, "data": {"name": "strat", "options": [{"name": "name", "value": "split"}]}}).get_json()
    assert f"/strats/{sid}/3d" in r["data"]["content"] or "In 3D" in r["data"]["content"]


def test_stats_and_lineup(app, monkeypatch):  # noqa: F811 (fixture)
    """5.83: /stats (your last 10 games) and /lineup."""
    c = setup_admin(app)
    store, tid, pids, sent = _setup(app, c, monkeypatch)
    me = store.user_by_name("manuel")
    t = store.team(tid)
    store.update_team(tid, maps=["Bind"], members=[dict(m, discord_id=KA) if m["pid"] == pids[0] else m for m in t.member_list])
    base = {"guild_id": GUILD, "channel_id": CHAN, "member": {"user": {"id": KA}}}
    r = signed(c, {**base, "type": 2, "data": {"name": "stats"}}).get_json()
    assert "last" in r["data"]["content"] or "No games" in r["data"]["content"]
    store.add_lineup(tid, me.id, map="Bind", agent="Viper", title="Wall B long", site="B", url="https://youtu.be/abcdefghijk")
    r = signed(c, {**base, "type": 2, "data": {"name": "lineup", "options": [{"name": "map", "value": "bi"}, {"name": "agent", "value": "vip"}]}}).get_json()
    assert "Wall B long" in r["data"]["content"] and "Lineups: Bind, Viper" in r["data"]["content"]
    r = signed(c, {**base, "type": 2, "data": {"name": "lineup", "options": [{"name": "map", "value": "zz"}]}}).get_json()
    assert r["data"]["flags"] == 64
    txt = db.stats_text("A", [{"won": 1, "acs": 200, "kills": 20, "deaths": 10, "agent": "Jett", "started_at": "2"},
                              {"won": 0, "acs": 100, "kills": 10, "deaths": 10, "agent": "Jett", "started_at": "1"}])
    assert "1–1 · ACS 150 · K/D 1.50 · Jett" in txt and txt.splitlines()[1] == "🟩 🟥"
