"""5.42: who's online, for everyone: /api/online lists the accounts active in the last 5 minutes (you first, then by
name) with the teams you share; Account › "Show others when I'm online" hides you; the menu shows the count and the
list."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from helpers import login, make_user, setup_admin

ROOT = Path(__file__).parents[2]


def test_who_is_online(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    b = make_user(app, a, "mate")
    make_user(app, a, "away")
    s = login(app, "away", "user-pass-123")
    s.get("/account")
    me, mate, away = (store.user_by_name(n) for n in ("manuel", "mate", "away"))
    old = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat(timespec="seconds")
    store._exec("UPDATE users SET last_seen = ? WHERE id = ?", (old, away.id))          # gone for half an hour
    tid = store.create_team(me.id, "Peek")
    store.add_team_access(tid, mate.id)
    b.get("/account")
    r = b.get("/api/online").get_json()                                                # not an admin: sees everyone
    assert [p["name"] for p in r["people"]] == ["mate", "manuel"] and r["n"] == 2 and r["minutes"] == 5
    assert r["people"][0]["you"] and r["people"][1]["teams"] == ["Peek"]
    # hidden: the others don't see you, you see yourself marked
    a.post("/account", data={"display_name": "", "email": ""})                           # show_online unticked
    assert json.loads(store.user(me.id).prefs)["hide_online"] is True
    assert [p["name"] for p in b.get("/api/online").get_json()["people"]] == ["mate"]
    mine = a.get("/api/online").get_json()
    assert mine["people"][0]["you"] and mine["people"][0]["hidden"] and mine["n"] == 1
    # the look form keeps it
    a.post("/account", data={"look": "1", "style": "classic"})
    assert json.loads(store.user(me.id).prefs)["hide_online"] is True
    a.post("/account", data={"display_name": "", "email": "", "show_online": "1"})
    assert len(b.get("/api/online").get_json()["people"]) == 2
    # the menu and the account page
    page = b.get("/account").data.decode()
    assert 'id="online-btn"' in page and 'id="online-pop"' in page and 'name="show_online"' in page
    # logged out: nothing
    assert app.test_client().get("/api/online").status_code in (302, 401)


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("online", "Who's online", "(you)",
              'Show others when I\'m online and when I was last online (the "online" list in the menu, team pages)',
              "Hidden from the others (Account)", "Online: Nexus open in the last # minutes."):
        assert k in de and "ß" not in de[k], k
    js = (ROOT / "nexus/web/static/ui.js").read_text()
    assert "fetch('/api/online'" in js and "document.visibilityState !== 'visible'" in js
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 42, 0)
    assert "## 5.42.0" in (ROOT / "CHANGELOG.md").read_text()
