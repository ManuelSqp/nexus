"""5.77: Ctrl+K finds the new pages and opponent notes, the admin's weekly part, the usage page."""
import json

from helpers import setup_admin

from nexus.stats import usage as us
from nexus.stats import weekmail as wm


def test_usage_pure():
    d = {}
    us.add(d, "2026-12-07", "team_match", 1)
    us.add(d, "2026-12-07", "team_match", 1)
    us.add(d, "2026-12-07", "team_match", 2)
    us.add(d, "2026-12-06", "stats", 1)
    c = us.compact(d, "2026-12-07")
    assert c["2026-12-07"]["team_match"] == [3, [1, 2]] and c["2026-12-06"]["stats"] == [1, 1]   # old days: no ids
    t = us.table(c, ["2026-12-07", "2026-12-06"])
    assert t[0] == {"endpoint": "team_match", "feature": "Match screen", "visits": 3, "accounts": 2, "days": 1}
    assert "Strat book" in us.unused(c, ["2026-12-07"])


def test_admin_text():
    txt = wm.admin_text([{"state": "ok"}, {"state": "bad", "title": "Backups", "detail": "none for 3 days"}],
                        {"users": 3, "teams": 1, "players": 7, "top": ["Match screen"]}, "https://n")
    assert "✗ Backups: none for 3 days" in txt and "3 accounts, 1 teams, 7 players." in txt and "Match screen" in txt
    assert "All 1 health checks are fine." in wm.admin_text([{"state": "ok"}], {})


def test_usage_page_and_search(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    a.get(f"/teams/{tid}/month")
    a.get(f"/teams/{tid}/month")
    page = a.get("/settings/usage").data.decode()
    assert "Month" in page and "Not opened in 30 days" in page
    data = json.loads(store.get("usage_counts"))
    assert list(data.values())[0]["team_month"][0] == 2
    a.post(f"/teams/{tid}/premier/team/abc-1/notes", data={"text": "they rush B on pistols"})
    idx = a.get("/api/search-index").get_json()
    items = idx if isinstance(idx, list) else idx.get("items", idx)
    labels = json.dumps(items)
    assert "month \\u00b7 duties" in labels and "they rush B on pistols" in labels and "Find a scrim" in labels


def test_usage_keys_for_discord_and_the_app():
    """Freeze: Discord commands and buttons, and the Windows app, are counted too (the review mustn't undercount them)."""
    assert us.discord_key({"type": 2, "data": {"name": "today"}}) == "discord:/today"
    assert us.discord_key({"type": 3, "data": {"custom_id": "av:3:2026-12-05:yes"}}) == "discord:btn:availability"
    assert us.discord_key({"type": 3, "data": {"custom_id": "zz:1"}}) == "discord:btn:zz"
    assert us.discord_key({"type": 1}) is None and us.discord_key({"type": 2, "data": {}}) is None
    assert us.app_key("companion_status") == us.app_key("companion_inbox") == "app:running"
    assert us.app_key("companion_replay") == "app:replays" and us.app_key("companion_login") is None
    assert us.app_key("companion_new_thing") == "app:companion_new_thing"
    assert us.feature_name("discord:/today") == "Discord /today"
    assert us.feature_name("discord:btn:votes") == "Discord buttons: votes"
    assert us.feature_name("app:replays") == "App: replay files" and us.feature_name("team_match") == "Match screen"
    d = {}
    us.add(d, "2026-12-08", "discord:/today", "d1")
    us.add(d, "2026-12-08", "discord:/today", "d2")
    assert us.table(d, ["2026-12-08"])[0] == {"endpoint": "discord:/today", "feature": "Discord /today", "visits": 2,
                                              "accounts": 2, "days": 1}
    left = us.unused(d, ["2026-12-08"], ["today", "next"])
    assert "Discord /next" in left and "Discord /today" not in left
    assert "Discord /next" not in us.unused(d, ["2026-12-08"])               # no bot set up: commands aren't listed


def test_usage_counts_the_windows_app(app):
    from helpers import ADMIN_PW
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    anon = app.test_client()
    token = anon.post("/api/companion/login", json={"username": "manuel", "password": ADMIN_PW, "device": "PC"}).get_json()["token"]
    H = {"Authorization": f"Bearer {token}"}
    assert anon.get("/api/companion/me", headers=H).status_code == 200
    assert anon.get("/api/companion/inbox", headers=H).status_code == 200
    page = a.get("/settings/usage").data.decode()
    assert "App: running" in page and "Discord commands and Windows app" in page
    day = json.loads(store.get("usage_counts"))
    counts = list(day.values())[-1]
    assert counts["app:running"][0] == 2 and "companion_login" not in counts and "app:companion_login" not in counts


def test_cut_list_and_sources(app):
    """Settings › Usage: every page nobody opened (not only the named ones), and where positions came from."""
    from helpers import setup_admin

    from nexus.stats import usage as us
    data = {"2026-12-01": {"team_strats": [3, 1]}}
    days = ["2026-12-02", "2026-12-01"]
    eps = ["team_strats", "team_calls", "api_stats", "settings", "static", "trainer", "companion_status"]
    assert us.pages(eps) == ["team_calls", "team_strats", "trainer"]
    assert us.cut_list(data, days, eps) == ["team calls", "Aim trainer"]
    assert us.counting_since(data) == "2026-12-01"
    c = setup_admin(app)
    page = c.get("/settings/usage").data.decode()
    assert "Nobody opened these" in page and "Where the coaching" in page and "Not decided yet" in page
