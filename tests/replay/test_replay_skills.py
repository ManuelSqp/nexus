"""Aim and movement from replay files (stats/replayskills.py): still when fighting, the pre-aim angle and facing
the enemy, measured for every player, kept next to the replay and graded in the skills."""
import gzip
import json

from nexus import replayfile
from nexus.pipeline import load_match_from_file
from nexus.stats import replayskills, skills


def _pair(m):
    a = next(p for p in m.players.values() if p.team == m.teams[0])
    b = next(p for p in m.players.values() if p.team == m.teams[1])
    return a, b


def _replay(m, fights=5):
    """a stands at (0, 0) looking along +x; b runs along +y at (1000, y) looking along +y; a kills b at y = 0."""
    a, b = _pair(m)
    pos = {a.puuid.lower(): [], b.puuid.lower(): []}
    deaths = []
    for f in range(fights):
        t0 = 10000 * (f + 1)
        for i in range(-10, 1):
            t = t0 + 100 * i
            pos[a.puuid.lower()].append([t, 0.0, 0.0, 0.0, 0.0])
            pos[b.puuid.lower()].append([t, 1000.0, 50.0 * i, 0.0, 90.0])       # 5 m/s
        deaths.append([t0, a.puuid.lower(), b.puuid.lower()])
    return {"format": replayfile.FORMAT, "match_id": m.match_id.lower(), "pos": pos, "deaths": deaths, "rounds": []}


def test_duels_measure_both_sides(synthetic):
    m = load_match_from_file(synthetic["match"])
    a, b = _pair(m)
    d = replayskills.duels(_replay(m), m)
    # 0.5 s before each kill b was at (1000, -250): 14 deg off a's view; a stood 76 deg off b's view
    assert d[a.puuid] == {"tier": d[a.puuid]["tier"], "fights": 5, "still": 100.0, "preaim": 14.0, "facing": 100.0}
    assert d[b.puuid]["still"] == 0.0 and d[b.puuid]["preaim"] == 76.0 and d[b.puuid]["facing"] == 0.0
    few = replayskills.duels(_replay(m, fights=3), m)                    # under MIN_FIGHTS: not measured
    assert few[a.puuid]["still"] is None and few[a.puuid]["preaim"] is None and few[a.puuid]["fights"] == 3
    others = [p for p in m.players if p not in (a.puuid, b.puuid)]
    assert all(d[p]["fights"] == 0 and d[p]["still"] is None for p in others)


def test_kept_next_to_the_replay_and_pooled(synthetic, tmp_path):
    m = load_match_from_file(synthetic["match"])
    a, _ = _pair(m)
    rd = tmp_path / "replays"
    rd.mkdir()
    with gzip.open(replayfile.data_file(rd, m.match_id.lower()), "wt") as f:
        json.dump(_replay(m), f)
    assert replayskills.cached(rd, m.match_id) is None                   # not measured yet, no match given
    got = replayskills.cached(rd, m.match_id, m)
    assert got[a.puuid]["still"] == 100.0 and (rd / f"{m.match_id.lower()}.duels.json").is_file()
    assert replayskills.cached(rd, m.match_id) == got                    # read back without the match
    pool = replayskills.pool(rd)
    assert len(pool) == len([p for p in m.players.values() if p.tier]) and pool[0]["match"] == m.match_id.lower()
    assert replayskills.pool(rd, exclude=m.match_id) == [] and replayskills.cached(rd, "../x", m) is None


def test_aim_and_movement_graded_against_replays(synthetic):
    from nexus.stats import games
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    row = games.row_from_match(m, me.puuid, None)
    t = skills.tier_id(me.tier)
    rpool = [{"tier": t, "still": 30 + i, "preaim": 10 + i * 0.5, "facing": 40 + i, "match": f"r{i // 10}"}
             for i in range(40)]
    sk = skills.build(row, 50, me.tier, [], {"still": 80, "preaim": 8.0, "facing": 75}, rpool)
    by = {s["name"]: s for s in sk["skills"]}
    assert [s["name"] for s in sk["skills"]] == ["Aim", "Precision", "Movement", "Impact", "Entry", "Teamplay",
                                                  "Game sense", "Round swing"]
    assert by["Movement"]["pct"] == 100 and by["Movement"]["grade"] == "S"        # stiller than all 40
    aim = {x["label"]: x for x in by["Aim"]["metrics"]}
    assert aim["Pre-aim angle"]["value"] == "8.0°" and aim["Pre-aim angle"]["pct"] == 100    # lower is better
    assert skills.build(row, 50, me.tier, [], None, rpool)["skills"][0]["pct"] is None       # no replay: ungraded
    assert skills.build(row, 50, me.tier, [], {"still": 60}, rpool[:20])["skills"][2]["pct"] is None   # too few


def test_home_grades_aim_from_your_replays(app, synthetic):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parents[1]))
    from helpers import add_profile, setup_admin
    from nexus.stats import games
    c = setup_admin(app)
    pid = add_profile(c)
    store = app.extensions["nexus"]["store"]
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    other = next(p for p in m.players.values() if p.team != me.team)
    row = {**games.row_from_match(m, me.puuid, None), "queue": "competitive"}
    t = skills.tier_id(me.tier)
    lobby = {f"g{i}": {**row, "match_id": f"g{i}", "peers": [[t, 150.0, .7, .7, .3, 140.0, .2, .7, 1, 1, 50]] * 9}
             for i in range(5)}
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "", "puuid": me.puuid,
                                                      "games": {row["match_id"]: row, **lobby}})
    rd = store.data_dir / "replays"
    rd.mkdir(parents=True, exist_ok=True)
    data = _replay(m)
    data["pos"] = {me.puuid.lower(): data["pos"].pop(_pair(m)[0].puuid.lower()),
                   other.puuid.lower(): data["pos"].pop(_pair(m)[1].puuid.lower())}
    data["deaths"] = [[tt, me.puuid.lower(), other.puuid.lower()] for tt, _, _ in data["deaths"]]
    with gzip.open(replayfile.data_file(rd, m.match_id.lower()), "wt") as f:
        json.dump(data, f)
    for i in range(4):                                  # other measured replays: players of your rank
        (rd / f"r{i}.duels.json").write_text(json.dumps({"v": replayskills.VERSION, "match_id": f"r{i}", "players": {
            f"p{j}": {"tier": t, "fights": 9, "still": 20.0 + j, "preaim": 30.0 + j, "facing": 30.0 + j}
            for j in range(10)}}))
    page = c.get("/").data.decode()
    assert (rd / f"{m.match_id.lower()}.duels.json").is_file()            # measured on first view
    assert "Pre-aim angle" in page and "Still when fighting" in page and ">Movement<" in page
    assert "better than 100 %" in page                                     # stiller than every one of them
