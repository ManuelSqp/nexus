"""5.60: watch a 3D replay together (one hosts, everyone with the link follows), and the buy helper on the match
screen (the loss bonus and the buy call)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import UID, _replay  # noqa: E402
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus.stats import buycalc as bc  # noqa: E402
from nexus.web import replayview  # noqa: E402

ROOT = Path(__file__).parents[2]


def test_watch_together(app, synthetic, monkeypatch):  # noqa: F811
    _replay(app, synthetic)
    host = setup_admin(app)
    pid = add_profile(host)
    page = host.get(f"/profiles/{pid}/replay/{UID}").data.decode()
    assert 'id="rv-watch"' in page and "Watch together" in page
    js = (ROOT / "nexus/web/static/replay.js").read_text()
    assert "watchTick" in js and "Follow the host" in js
    base = f"/api/replay/{UID}/watch"
    r = host.post(f"{base}?pid={pid}", json={"round": 1, "t": 12.5, "playing": True, "speed": 1, "mode": "free",
                                            "cam": {"x": 1, "y": 30, "z": 2, "yaw": 0.5, "pitch": -1}})
    code = r.get_json()["code"]
    assert len(code) == 8 and r.get_json()["url"].endswith(f"watch={code}")
    mate = make_user(app, host, "mate")
    store = app.extensions["nexus"]["store"]
    tid = store.create_team(store.user_by_name("manuel").id, "Peek")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])
    store.add_team_access(tid, store.user_by_name("mate").id)
    d = mate.get(f"{base}/{code}?pid={pid}").get_json()
    assert d["state"]["round"] == 1 and d["state"]["t"] == 12.5 and d["state"]["playing"] and d["host"] and not d["you_host"]
    assert d["state"]["cam"] == {"x": 1.0, "y": 30.0, "z": 2.0, "yaw": 0.5, "pitch": -1.0}
    seq = d["seq"]
    assert mate.post(f"{base}/{code}?pid={pid}", json={"state": {"round": 2, "t": 0}}).status_code == 403   # not the host
    d = host.post(f"{base}/{code}?pid={pid}", json={"state": {"round": 2, "t": 3, "playing": False, "speed": 2, "mode": "player", "follow": 3}}).get_json()
    assert d["viewers"] == 1 and d["names"] == ["mate"] and d["you_host"]
    d = mate.get(f"{base}/{code}?pid={pid}").get_json()
    assert d["seq"] == seq + 1 and d["state"]["round"] == 2 and d["state"]["speed"] == 2.0 and d["state"]["follow"] == 3
    assert host.post(f"{base}/{code}?pid={pid}", json={"state": {"round": 999, "t": 0}}).status_code == 400
    assert host.post(f"{base}/{code}?pid={pid}", json={"state": {"round": 0, "t": 0, "speed": 3}}).status_code == 400
    # the host left: someone else takes over
    assert mate.post(f"{base}/{code}?pid={pid}", json={"take": True}).status_code == 409
    room = app.extensions["nexus"]["replay_rooms"][f"{UID.lower()}:{code}"]
    room["host_at"] -= replayview.WATCH_IDLE_S + 1
    assert mate.get(f"{base}/{code}?pid={pid}").get_json()["host_idle"]
    d = mate.post(f"{base}/{code}?pid={pid}", json={"take": True}).get_json()
    assert d["you_host"] and d["host"] == "mate"
    assert host.post(f"{base}/{code}?pid={pid}", json={"state": {"round": 0, "t": 0}}).status_code == 403
    # unknown or ended rooms, and people who may not open the match
    assert host.get(f"{base}/abcdef12?pid={pid}").status_code == 404
    assert host.get(f"{base}/../x?pid={pid}").status_code == 404
    outsider = make_user(app, host, "outsider")
    assert outsider.get(f"{base}/{code}?pid={pid}").status_code == 404
    room["at"] = time.time() - replayview.WATCH_KEEP_S - 1
    assert host.get(f"{base}/{code}?pid={pid}").status_code == 404


def test_buy_rules():
    s = bc.state([])
    assert s["round"] == 1 and s["first"] and s["side"] == "attack" and bc.call(s, None)["buy"] == "pistol"
    s = bc.state([{"won": False}])                 # lost the pistol
    assert s["round"] == 2 and s["streak"] == 1 and s["if_lose"] == 2400 and s["if_lose_plant"] == 2700 and s["if_win"] == 3000
    assert bc.call(s, 2000)["buy"] == "save"        # 2000 + 2400 = 4400: save now, full buy next
    s = bc.state([{"won": False}] * 3)
    assert s["streak"] == 3 and s["if_lose"] == 2900
    c = bc.call(s, 4500)
    assert c["buy"] == "full" and c["after_full"] == 600 and c["next_if_lose"] == 3500 and "no full buy then" in c["text"]
    c = bc.call(bc.state([{"won": True}] * 2), 8000)
    assert c["buy"] == "full" and "buy again" in c["text"]
    assert bc.call(bc.state([{"won": False}] * 2), 500)["buy"] == "force"     # 500 + 2900 < 3900: saving doesn't help
    # the second half starts over: pistol, no bonus; sides swap
    s = bc.state([{"won": False}] * 12)
    assert s["round"] == 13 and s["first"] and s["streak"] == 0 and s["side"] == "defense"
    s = bc.state([{"won": False}] * 12 + [{"won": False}])
    assert s["streak"] == 1 and s["if_lose"] == 2400
    # overtime from 12–12
    s = bc.state([{"won": i % 2 == 0} for i in range(24)])
    assert s["overtime"] and s["if_lose"] == 5000 and bc.call(s, 0)["buy"] == "overtime" and s["side"] == "attack"
    assert bc.state([{"won": True}] * 13)["over"] and not bc.state([{"won": True}] * 12)["over"]
    assert bc.side_of(26, "attack") == "defense" and bc.side_of(13, "defense") == "attack"


def test_buy_api(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    d = c.get(f"/api/teams/{tid}/buy").get_json()
    assert d["state"]["round"] == 1 and d["rounds"] == []
    c.post(f"/api/teams/{tid}/buy", json={"act": "start", "start": "defense"})
    c.post(f"/api/teams/{tid}/buy", json={"act": "lost"})
    d = c.post(f"/api/teams/{tid}/buy?lowest=1800", json={"act": "won", "plant": True}).get_json()
    assert d["start"] == "defense" and d["state"]["us"] == 1 and d["state"]["them"] == 1 and d["rounds"][1]["plant"]
    assert d["call"]["buy"] in ("save", "force", "full")
    d = c.post(f"/api/teams/{tid}/buy", json={"act": "undo"}).get_json()
    assert d["state"]["round"] == 2
    assert c.post(f"/api/teams/{tid}/buy", json={"act": "nope"}).status_code == 400
    assert c.get(f"/api/teams/{tid}/buy?lowest=abc").status_code == 200
    # it's kept for the day only
    t = store.team(tid)
    info = t.sync_info
    info["buy"]["day"] = "2026-01-01"
    store.update_team(tid, sync=info)
    assert c.get(f"/api/teams/{tid}/buy").get_json()["rounds"] == []
    assert make_user(app, c, "xuser").get(f"/api/teams/{tid}/buy").status_code == 404
    store.update_team(tid, maps=["Lotus"])
    page = c.get(f"/teams/{tid}/match").data.decode()
    assert 'id="buyhelp"' in page and "Lowest credits on the team now" in page
