"""5.132.0: when the others were last online. /api/online lists under "recent" the accounts not online now that were in
the last 30 days, newest first, with the teams you share; team pages get "seen" for everyone. Someone who unticks
"Show others when I'm online" hides that too; disabled accounts and ones never seen don't show."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from helpers import login, make_user, setup_admin

ROOT = Path(__file__).parents[2]


def _ago(store, uid, **kw):
    t = (datetime.now(timezone.utc) - timedelta(**kw)).isoformat(timespec="seconds")
    store._exec("UPDATE users SET last_seen = ? WHERE id = ?", (t, uid))
    return datetime.fromisoformat(t).timestamp()


def test_last_online_in_the_menu_and_on_team_pages(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    for n in ("mate", "earlier", "longago", "shy", "gone"):
        make_user(app, a, n)
        login(app, n, "user-pass-123").get("/account")
    me = store.user_by_name("manuel")
    u = {n: store.user_by_name(n) for n in ("mate", "earlier", "longago", "shy", "gone")}
    t_mate = _ago(store, u["mate"].id, hours=3)
    _ago(store, u["earlier"].id, days=2)
    _ago(store, u["longago"].id, days=45)                                   # older than 30 days: not listed
    _ago(store, u["shy"].id, hours=1)
    store.update_user(u["shy"].id, prefs=json.dumps({"hide_online": True}))   # hides last online too
    _ago(store, u["gone"].id, hours=1)
    store.update_user(u["gone"].id, disabled=1)
    tid = store.create_team(me.id, "Peek")
    store.add_team_access(tid, u["mate"].id)
    store.add_team_access(tid, u["shy"].id)

    r = a.get("/api/online").get_json()
    assert [p["name"] for p in r["people"]] == ["manuel"]                   # online now: only you
    assert [p["name"] for p in r["recent"]] == ["mate", "earlier"] and r["days"] == 30
    assert r["recent"][0]["seen"] == int(t_mate) and r["recent"][0]["teams"] == ["Peek"] and r["recent"][1]["teams"] == []

    people = a.get(f"/api/teams/{tid}/online").get_json()["people"]
    assert [p["name"] for p in people] == ["manuel", "mate", "shy"]           # offline: most recently online first
    team = {p["name"]: p for p in people}
    assert not team["mate"]["online"] and team["mate"]["seen"] == int(t_mate)
    assert team["shy"]["seen"] == 0 and not team["shy"]["online"]          # hidden: no time for the others
    assert team["manuel"]["you"] and team["manuel"]["seen"] > 0

    mate = login(app, "mate", "user-pass-123")                              # mate is back: online, not "recent"
    r2 = mate.get("/api/online").get_json()
    assert "mate" not in [p["name"] for p in r2["recent"]] and "manuel" in [p["name"] for p in r2["people"]]


def test_texts():
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text(encoding="utf-8"))
    for k in ("Last online", "# min ago", "# h ago", "yesterday #:#", "# days ago"):
        assert k in de and "ß" not in de[k], k
    js = (ROOT / "nexus/web/static/ui.js").read_text()
    assert "window.nexusLastOnline" in js and "data.recent" in js and "p.seen" in js
