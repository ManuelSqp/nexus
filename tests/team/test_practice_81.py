"""5.81: the routine builder, crosshair codes, the peek drill, the agent pool, map of the month."""
from datetime import datetime, timedelta, timezone

from helpers import add_profile, setup_admin

from nexus.stats import deeper as dp
from nexus.stats import peek as pk
from nexus.stats import trainer as tr


def test_plan_mix():
    p = tr.plan_mix(["tracking", "nope", "flicks"] if "flicks" in tr.SKILLS else ["tracking"], 15, [])
    assert p and p["kind"] == "mix" and p["items"] and p["name"].startswith("Your routine: Tracking")
    assert tr.plan_mix(["nope"], 15, []) is None


def test_peek():
    ps = [{"mode": "wide", "shot": 150, "react": 250, "exposed": 150}, {"mode": "wide", "shot": None, "react": 200, "exposed": 200},
          {"mode": "jiggle", "exposed": 120, "react": 220}, {"mode": "jiggle", "exposed": 260, "react": 220}]
    s = pk.summary(ps)
    assert s == {"wide": {"n": 2, "won": 50, "ms": 150}, "jiggle": {"n": 2, "won": 50, "ms": 190}}
    assert pk.clean([{"mode": "x", "exposed": "9e9", "react": 1}]) == [{"mode": "wide", "exposed": 5000, "shot": None, "react": 100}]


def test_agent_pool():
    now = datetime(2026, 12, 8, tzinfo=timezone.utc)
    r = lambda a, won, d=1: {"agent": a, "won": won, "started_at": (now - timedelta(days=d)).isoformat()}   # noqa: E731
    pool = dp.agent_pool([("A", [r("Jett", 1)] * 10 + [r("Omen", 0)] * 3 + [r("Sova", 1, 200)]), ("B", [r("Omen", 1)])], now=now)
    assert pool["agents"] == ["Jett", "Omen"]
    c = pool["rows"][0]["cells"]
    assert c["Jett"]["level"] == "main" and c["Omen"]["level"] == "plays" and "Sova" not in c


def test_pages(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}], maps=["Bind"])
    page = a.get(f"/profiles/{pa}/trainer?mix=tracking&min=10").data.decode()
    assert 'id="mix"' in page and "Your routine: Tracking" in page
    a.post(f"/teams/{tid}/crosshairs", data={"pid": str(pa), "code": "0;P;c;5;h;0;0l;4;0o;2", "note": "Vandal"})
    assert "0;P;c;5;h;0;0l;4;0o;2" in a.get(f"/teams/{tid}/practice").data.decode()
    a.post(f"/teams/{tid}/crosshairs", data={"pid": str(pa), "code": "<script>"})
    assert store.team(tid).sync_info["crosshairs"][str(pa)]["code"].startswith("0;P")
    assert "Peek timing" in a.get(f"/profiles/{pa}/peek").data.decode()
    assert a.post(f"/profiles/{pa}/peek", json={"peeks": [{"mode": "wide", "shot": 100, "react": 200}] * 4}).get_json()["wide"]["won"] == 100
    assert "Who plays what" in a.get(f"/teams/{tid}/agents").data.decode()
    a.post(f"/teams/{tid}/month-map", data={"map": "Bind"})
    page = a.get(f"/teams/{tid}/practice").data.decode()
    assert "Map of the month: Bind" in page
    assert a.post(f"/teams/{tid}/month-map", data={"map": "Nope"}).status_code == 400
