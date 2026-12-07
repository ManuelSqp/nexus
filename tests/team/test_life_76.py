"""5.76: the month grid, duties, streak messages, milestones, birthdays."""
from datetime import date

from helpers import add_profile, setup_admin

from nexus.stats import teamlife as tl


def test_month_grid():
    w = tl.month_grid(2026, 12, [{"date": "2026-12-09", "time": "19:00", "what": "Match"}])
    assert len(w) == 5 and w[0][0]["date"] == "2026-11-30" and not w[0][0]["in_month"]
    assert w[1][2]["items"][0]["what"] == "Match"
    assert tl.month_grid(2026, 2, [])[-1][-1]["date"] == "2026-03-01"


def test_duties():
    ppl = [(1, "A"), (2, "B"), (3, "C")]
    a = tl.duties_for(["Book scrims", "Scout"], ppl, date(2026, 12, 7))
    b = tl.duties_for(["Book scrims", "Scout"], ppl, date(2026, 12, 14))
    assert a[0]["pid"] != b[0]["pid"] and a[0]["pid"] != a[1]["pid"] and tl.duties_for([], ppl, date.today()) == []


def test_streaks_and_milestones():
    W, L = True, False
    assert tl.streak_message("Peek", [L, W, W, W], [L, W, W]).startswith("🔥")
    assert tl.streak_message("Peek", [W, W, W, W], [W, W, W]).startswith("🔥")
    assert tl.streak_message("Peek", [W, W, W, L], [W, W, W]).startswith("⛔")
    assert tl.streak_message("Peek", [L, L, L, W], [L, L, L]).startswith("✅")
    assert tl.streak_message("Peek", [W, L], [W]) is None
    assert tl.milestones(101, 99, 1, 0) == ["🎉 100 games together!", "🏆 Your first Premier win!"]
    assert tl.clean_birthday("24.3.") == "03-24" and tl.clean_birthday("31.2.") is None and tl.clean_birthday("03-24") == "03-24"
    assert tl.birthdays_today([("A", "12-07"), ("B", "01-01")], date(2026, 12, 7)) == ["A"]


def test_month_page_and_tick(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}])
    a.post(f"/teams/{tid}/month", data={"act": "duties", "duties": "Book scrims\nScout"})
    today = date.today()
    a.post(f"/teams/{tid}/month", data={"act": "birthday", "pid": str(pa), "birthday": f"{today.day}.{today.month}."})
    page = a.get(f"/teams/{tid}/month").data.decode()
    assert "Book scrims: <b translate=\"no\">adv1ce</b>" in page and "🎂 adv1ce" in page
    store.update_team(tid, discord={"prep_url": "https://discord.com/api/webhooks/1/x"})
    sent = []
    monkeypatch.setattr("nexus.discord.post", lambda url, text, **kw: sent.append(text))
    app.extensions["nexus"]["life_tick"](force=True)
    assert any("Happy birthday, **adv1ce**" in x for x in sent)
    sent.clear()
    app.extensions["nexus"]["life_tick"](force=True)
    assert sent == []                                       # once a day
    a.post(f"/teams/{tid}/month", data={"act": "life"})
    assert store.team(tid).sync_info["life_off"] is True
