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
