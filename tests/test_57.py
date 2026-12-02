"""5.7: players link their Discord account themselves: the first button press or /me asks "Which player are you?",
picking yourself links you and saves the answer you pressed; "That's not me" undoes it; new commands register on
their own."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_498 import CHAN, GUILD, KA, ROLE, _setup, signed  # noqa: E402
from test_web import app, setup_admin, synthetic  # noqa: E402,F401

from nexus import discordbot as db  # noqa: E402

NEW = "999999999999999999"


def test_pure():
    members = [{"pid": 3, "name": "Ka", "riot_id": "Ka#EUW"}, {"pid": 4, "name": "Obi", "riot_id": ""}]
    menu = db.who_menu(7, "ab12cd34", members)[0]["components"][0]
    assert menu["type"] == db.SELECT and menu["custom_id"] == "who:7:ab12cd34"
    assert [o["value"] for o in menu["options"]] == ["3", "4"] and menu["options"][0]["description"] == "Ka#EUW"
    assert "description" not in menu["options"][1]
    many = [{"pid": i, "name": f"P{i}"} for i in range(40)]
    assert len(db.who_menu(1, "-", many)[0]["components"][0]["options"]) == db.MENU_MAX
    assert db.parse_who("who:7:ab12cd34") == (7, "ab12cd34") and db.parse_who("who:7:-") == (7, "-")
    assert db.parse_who("who:x:-") is None and db.parse_who("who:7:zz") is None and db.parse_who(None) is None
    assert db.unlink_button(7)[0]["components"][0]["custom_id"] == "me:7:unlink"
    h = db.commands_hash()
    assert len(h) == 16 and h == db.commands_hash()


def _press(c, tid, roles=(ROLE,), who=NEW):
    """/availability, then press Yes on the first day as someone Nexus doesn't know."""
    base = {"guild_id": GUILD, "channel_id": CHAN, "member": {"user": {"id": who}, "roles": list(roles)}}
    r = signed(c, {**base, "type": 2, "data": {"name": "availability"}}).get_json()
    btn = r["data"]["components"][0]["components"][1]
    day = btn["custom_id"].split(":")[2]
    r = signed(c, {**base, "type": 3, "data": {"custom_id": btn["custom_id"]},
                   "message": {"id": "888888888888888888", "content": "📅 head\nold", "components": r["data"]["components"]}})
    return base, day, r.get_json()


def test_link_on_first_press(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store, tid, pids, sent = _setup(app, c, monkeypatch)
    ext = app.extensions["nexus"]
    members, _ = ext["avail_members"](store.team(tid))
    # without the team's role: not allowed to pick a player
    _b, _d, r = _press(c, tid, roles=())
    assert r["data"]["flags"] == 64 and "team's role" in r["data"]["content"] and "components" not in r["data"]
    # with it: "Which player are you?" with everyone nobody has linked
    base, day, r = _press(c, tid)
    assert r["type"] == 4 and r["data"]["flags"] == 64 and "Which player" in r["data"]["content"]
    menu = r["data"]["components"][0]["components"][0]
    assert {o["value"] for o in menu["options"]} == {str(m["pid"]) for m in members}
    me = members[1]
    sent.clear()
    r = signed(c, {**base, "type": 3, "data": {"custom_id": menu["custom_id"], "values": [str(me["pid"])]}}).get_json()
    assert r["type"] == 7 and f"you're **{me['name']}**" in r["data"]["content"] and "Saved your **Yes**" in r["data"]["content"]
    assert "flags" not in r["data"] and r["data"]["components"] == []
    m = next(x for x in store.team(tid).member_list if x["pid"] == me["pid"])
    assert m["discord_id"] == NEW
    assert store.availability(tid, [day])[(me["pid"], day)]["state"] == "yes"
    patch = [(u, j) for meth, u, j in sent if meth == "PATCH"]
    assert patch and patch[0][0].endswith(f"/channels/{CHAN}/messages/888888888888888888")
    assert patch[0][1]["content"].startswith("📅 head") and "✓ " in patch[0][1]["content"]
    # from now on his buttons just work
    _b, _d, r = _press(c, tid)
    assert r["type"] == 7
    # the same menu again (old message): he's linked already
    r = signed(c, {**base, "type": 3, "data": {"custom_id": menu["custom_id"], "values": [str(members[0]["pid"])]}}).get_json()
    assert "linked to" in r["data"]["content"]
    # someone else can't take a player who's linked
    other = {**base, "member": {"user": {"id": "777777777777777770"}, "roles": [ROLE]}}
    r = signed(c, {**other, "type": 3, "data": {"custom_id": f"who:{tid}:-", "values": [str(me["pid"])]}}).get_json()
    assert r["type"] == 7 and "Which player" in r["data"]["content"]
    opts = {o["value"] for o in r["data"]["components"][0]["components"][0]["options"]}
    assert str(me["pid"]) not in opts
    assert next(x for x in store.team(tid).member_list if x["pid"] == me["pid"])["discord_id"] == NEW
    # a menu from another team
    r = signed(c, {**other, "type": 3, "data": {"custom_id": "who:99999:-", "values": ["1"]}}).get_json()
    assert "isn't from this team" in r["data"]["content"]


def test_me_and_unlink(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store, tid, pids, sent = _setup(app, c, monkeypatch)
    t = store.team(tid)
    store.update_team(tid, members=[dict(m, discord_id=KA) if m["pid"] == pids[0] else m for m in t.member_list])
    base = {"guild_id": GUILD, "channel_id": CHAN, "member": {"user": {"id": KA}, "roles": [ROLE]}}
    r = signed(c, {**base, "type": 2, "data": {"name": "me"}}).get_json()
    assert r["data"]["flags"] == 64 and "You're linked to" in r["data"]["content"]
    assert r["data"]["components"][0]["components"][0]["custom_id"] == f"me:{tid}:unlink"
    r = signed(c, {**base, "type": 3, "data": {"custom_id": f"me:{tid}:unlink"}}).get_json()
    assert r["type"] == 7 and "Which player" in r["data"]["content"]
    assert all(not m.get("discord_id") for m in store.team(tid).member_list)
    # /me while not linked: the menu right away, no answer waiting
    r = signed(c, {**base, "type": 2, "data": {"name": "me"}}).get_json()
    assert r["data"]["components"][0]["components"][0]["custom_id"] == f"who:{tid}:-"
    r = signed(c, {**base, "type": 3, "data": {"custom_id": f"who:{tid}:-", "values": [str(pids[0])]}}).get_json()
    assert "Linked" in r["data"]["content"] and "Saved" not in r["data"]["content"]
    # everyone linked: told to ask the owner
    store.update_team(tid, members=[dict(m, discord_id=f"55555555555555555{i}") for i, m in enumerate(store.team(tid).member_list)])
    r = signed(c, {**base, "member": {"user": {"id": NEW}, "roles": [ROLE]}, "type": 2, "data": {"name": "me"}}).get_json()
    assert "every player of the team is linked" in r["data"]["content"]


def test_commands_register_again(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store, tid, pids, sent = _setup(app, c, monkeypatch)
    tick = app.extensions["nexus"]["discord_commands_tick"]
    assert tick() == [GUILD] and store.get(f"discord_cmds:{GUILD}") == db.commands_hash()
    puts = [j for m, u, j in sent if m == "PUT" and u.endswith(f"/guilds/{GUILD}/commands")]
    assert puts and {x["name"] for x in puts[0]} >= {"me", "next"}
    assert tick() == []                                                       # once
    store.set(f"discord_cmds:{GUILD}", "old")
    assert tick() == [GUILD]
