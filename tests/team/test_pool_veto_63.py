"""5.63: the map pool changes (the team's maps follow, a push, what's on maps that left, a new map's checklist), and
the team's vote on playoff bans."""
from helpers import make_user, setup_admin
from test_discord_bot import _setup

from nexus.stats import mappool as mpl

OLD = ["Abyss", "Bind", "Corrode", "Haven", "Lotus", "Summit", "Sunset"]
NEW = ["Ascent", "Bind", "Corrode", "Haven", "Lotus", "Split", "Summit"]


def sched(maps):
    return {"weeks": [{"week": i + 1, "map": m, "starts": "2027-01-0" + str(i + 1), "ends": "2027-01-09"} for i, m in enumerate(maps)]}


def test_pool_rules():
    assert mpl.pool_of(sched(OLD)) == OLD and mpl.pool_of(sched(OLD[:3])) == [] and mpl.pool_of(None) == []
    assert mpl.change(OLD, NEW) == {"added": ["Ascent", "Split"], "removed": ["Abyss", "Sunset"]}
    assert mpl.change(None, NEW) is None and mpl.change(OLD, OLD) is None
    items = mpl.checklist("Split", [{"side": "attack"}, {"side": "defense"}], 3, {"A": 3, "B": 1}, ["A"], ["A", "B"], False)
    done = {i["id"]: i["done"] for i in items}
    assert done == {"walk": False, "lineups": True, "strats": True, "games": False, "3d": False}


def test_pool_change(app, monkeypatch):
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    ext = app.extensions["nexus"]
    pj = ext["premier"]
    me = store.user_by_name("manuel")
    store.update_team(tid, maps=OLD)
    store.create_strat(tid, me.id, "Sunset", "attack", "B rush", {"steps": []})
    monkeypatch.setattr(pj, "schedule_for", lambda t: sched(OLD))
    assert ext["pool_tick"](force=True) == []                     # the first time: just noted
    monkeypatch.setattr(pj, "schedule_for", lambda t: sched(NEW))
    assert ext["pool_tick"](force=True) == [tid]
    t = store.team(tid)
    assert sorted(t.map_list) == sorted(["Bind", "Corrode", "Haven", "Lotus", "Summit", "Ascent", "Split"])
    box = store.inbox(me.id)[0]
    assert box["title"].endswith("the map pool changed") and "In: Ascent, Split" in box["body"] and box["kind"] == "maps"
    assert ext["pool_tick"](force=True) == []                     # once
    page = c.get(f"/teams/{tid}/strats").data.decode()
    assert 'id="pool"' in page and "New map:" in page and "1 strats" in page
    page = c.get(f"/teams/{tid}/practice").data.decode()
    assert "New map:" in page and "walks" in page
    # ticking "I did" for your own player (the owner's linked player)
    members = [dict(m, user_id=me.id) if m["pid"] == pids[0] else m for m in t.member_list]
    store.update_team(tid, members=members)
    c.post(f"/teams/{tid}/newmap/Split/walked")
    assert pids[0] in store.team(tid).sync_info["newmaps"]["Split"]["walked"]
    c.post(f"/teams/{tid}/newmap/Split/walked")
    assert pids[0] not in store.team(tid).sync_info["newmaps"]["Split"]["walked"]
    assert c.post(f"/teams/{tid}/newmap/Nope/walked").status_code == 404


def test_veto_vote(app, monkeypatch):
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    pj = app.extensions["nexus"]["premier"]
    idx = pj.scout_index(tid).get("teams") or {}
    team_id = next(iter(idx), None)
    if team_id is None:                                            # scout one team for the page
        from nexus.web.premierjobs import _write, slug
        team_id = "team-2"
        _write(pj.scout_dir(tid) / f"{slug(team_id)}.json", {"id": team_id, "name": "Blue", "tag": "BLU", "matches": 0, "maps": {},
                                                             "players": [], "pistols": {"played": 0, "won": 0}, "comps": []})
    url = f"/teams/{tid}/premier/team/{team_id}"
    page = c.get(url).data.decode()
    assert 'id="veto"' in page and "Your vote: ban" in page
    pool = store.team(tid).map_list or []
    if len(pool) < 3:
        store.update_team(tid, maps=OLD)
        pool = OLD
    c.post(url + "/veto", data={"ban": [pool[0], pool[1], pool[2]], "pick": pool[3]})
    mate = make_user(app, c, "mate")
    store.add_team_access(tid, store.user_by_name("mate").id)
    mate.post(url + "/veto", data={"ban": [pool[0]], "pick": pool[3]})
    v = store.team(tid).sync_info["veto_votes"][team_id]["votes"]
    assert len(v) == 2 and v[str(store.user_by_name("manuel").id)]["bans"] == pool[:2]          # 2 bans at most
    page = c.get(url).data.decode()
    assert "(2)" in page
    assert mate.post(url + "/veto", data={"act": "lock", "lock_ban": [pool[0]]}).status_code in (403, 404)
    c.post(url + "/veto", data={"act": "lock", "lock_ban": [pool[0], pool[1]], "lock_pick": pool[3]})
    lock = store.team(tid).sync_info["veto_votes"][team_id]["lock"]
    assert lock["bans"] == pool[:2] and lock["pick"] == pool[3]
    assert "Set:" in c.get(url).data.decode()
    mate.post(url + "/veto", data={})
    assert str(store.user_by_name("mate").id) not in store.team(tid).sync_info["veto_votes"][team_id]["votes"]
    assert c.post(f"/teams/{tid}/premier/team/nope/veto").status_code == 404
