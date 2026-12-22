"""5.139.0: ultimates and orbs from the replay files (nexus/replayfile.py, stats/ultpoints.py): the points at every
moment, who took which orb, ultimates that waited or were never used. The side switch isn't a use."""
import json
import shutil

from test_replay_files import BUY_MS, GAP_MS, data, fake_replay, map_info, match  # noqa: F401 (fixtures from the same folder)

from nexus import replayfile
from nexus.stats import replaystats as rs
from nexus.stats import ultpoints as up


def test_points_and_orbs_from_the_export(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    def row(t, actor, name, v):
        return {"time_ms": t, "group_path": "/x", "actor_net_guid": actor, "field_name": name, "value_i64": v}
    pq.write_table(pa.Table.from_pylist([
        row(100, 34, "NumUltimatePoints", 1), row(100, 34, "TotalAcquiredUltimatePoints", 1),
        row(900, 34, "NumUltimatePoints", 0), row(500, 99, "NumUltimatePoints", 5), row(50, 34, "Ping", 20)]),
        tmp_path / "fields.parquet")
    assert replayfile._ult_points(tmp_path, {34: "aaa"}) == {"aaa": [[100, 1, 1], [900, 0, 1]]}     # 99 is no player
    orb = "/Game/GameObjects/CollectibleOrbs/UltPointOrb.UltPointOrb_C"
    pq.write_table(pa.Table.from_pylist([
        {"actor_net_guid": 7, "event": "open", "time_ms": 10, "class_path": orb, "spawn_x": -2700.0, "spawn_y": 5.0},
        {"actor_net_guid": 8, "event": "open", "time_ms": 10, "class_path": orb, "spawn_x": 1.0, "spawn_y": 2.0},
        {"actor_net_guid": 7, "event": "close", "time_ms": 100, "class_path": orb, "spawn_x": None, "spawn_y": None},
        {"actor_net_guid": 9, "event": "open", "time_ms": 10, "class_path": "/Game/Other", "spawn_x": 1.0, "spawn_y": 2.0}]),
        tmp_path / "actors.parquet")
    assert replayfile._orbs(tmp_path) == [[10, 100, -2700, 5], [10, None, 1, 2]]
    assert replayfile._ult_points(tmp_path / "none", {1: "a"}) == {} and replayfile._orbs(tmp_path / "none") == []


def _replay(mt, me, others):
    """me: ready (7 points) from round 2 on, used in round 4; an orb in round 1 that me takes; everybody back to 0 at
    the start of the last round (the side switch)."""
    d = fake_replay(mt)
    start = lambda r: 5000 + r * GAP_MS  # noqa: E731
    last = len(mt.rounds) - 1
    ult = {p: [[start(0) + 10, 1, 1], [start(last) + 5, 0, 1]] for p in others}
    orb_t = start(1) + BUY_MS + 3000
    ult[me] = [[start(0) + 10, 5, 5], [orb_t, 6, 6], [start(1) + BUY_MS + 9000, 7, 7], [start(4) + BUY_MS + 12000, 0, 7],
               [start(5) + 10, 3, 10], [start(last) + 5, 0, 10]]
    d["ult"] = ult
    x, y = next((q[1], q[2]) for q in d["pos"][me] if q[0] >= orb_t)
    d["orbs"] = [[start(1) + 100, orb_t, round(x), round(y)], [start(1) + 100, start(2), 9999, 9999]]
    return d


def test_ready_used_and_orbs(tmp_path, data, match):  # noqa: F811
    me = match.find_player("adv1ce", "LFT").puuid
    others = [p for p in match.players if p != me]
    d = _replay(match, me, others)
    u = up.match_ults(match, d, replayfile.align(d, match)[0])
    agent = match.players[me].agent
    assert u["costs"] == {agent: 7}                                            # what he had right before using it
    rs_ = u["players"][me]
    assert rs_[2][3] == 7 and rs_[4][4] == 12.0 and [r[5] for r in rs_][:3] == [0, 1, 0]
    assert all(r[4] is None for p in others for r in u["players"][p])          # the side switch isn't a use
    p = up.player([({"started_at": "2026-12-21T20:00:00Z", "match_id": "m"}, u, agent, "Haven")], me, up.learn_costs([u]))
    assert (p["ready"], p["used"], p["uses"], p["wait"], p["sat"], p["orbs"], p["left"]) == (3, 1, 1, 3.0, 3, 1, 0)
    assert all(x["round"] in (3, 4) for x in p["lost_ready"])
    assert up.match_ults(match, fake_replay(match), {}) is None                # an older replay without the points


def test_never_used_before_the_half_was_over():
    rows = [[i, "attack", 0, 8, None, 0, 0] for i in range(4)] + [[4, "defense", 0, 0, None, 0, 0]]
    p = up.player([({}, {"players": {"me": rows}}, "Sova", "Ascent")], "me", {"Sova": 8})
    assert p["left"] == 1 and p["sat"] == 4 and p["wait"] is None and len(p["lost_ready"]) == 4
    assert up.player([({}, {"players": {"me": rows}}, "Sova", "Ascent")], "me", {})["ready"] == 0   # cost not known: no claim


def test_team_orbs_and_pages(app, tmp_path):
    from helpers import add_profile, setup_admin
    assert up.team([({"players": {"a": [[0, "attack", 1, 0, None, 2, 1]]}}, {"a", "b"})], {"a": "Mia"}) == [
        {"name": "Mia", "games": 1, "orbs": 2, "deaths": 1, "per_game": 2.0}]
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/rounds")
    assert page.status_code == 200 and 'id="ults"' not in page.get_data(as_text=True)      # no replays: no card


def test_metrics_file_has_them(tmp_path, data, match):  # noqa: F811
    me = match.find_player("adv1ce", "LFT").puuid
    rdir, cache = tmp_path / "replays", tmp_path / "cache"
    replayfile._write(replayfile.data_file(rdir, match.match_id), _replay(match, me, [p for p in match.players if p != me]))
    shutil.copytree(data["cache"], cache)
    (cache / "matches").mkdir(exist_ok=True)
    shutil.copy(data["match"], cache / "matches" / f"{match.match_id}.json")
    rows = [{"match_id": match.match_id, "source": "full", "map": match.map_name, "agent": match.players[me].agent,
             "started_at": "2026-12-21T20:00:00Z"}]
    u = rs.ults(rdir, cache, rows, me)
    assert u["ready"] == 3 and json.loads(rs.metrics_file(rdir, match.match_id).read_text())["ult"]["costs"]
    f = rs.facts(rs.player(rdir, cache, rows, me), dict(u, rounds=40, ready=6))
    assert "Your ultimate was ready" in f["ultimates"]
