"""5.142.0: rotations and entry order from the replay files (stats/teammoves.py), measured from the spike's spot."""
import json
import shutil
from types import SimpleNamespace as NS

from test_replay_files import data, fake_replay, map_info, match  # noqa: F401 (fixtures from the same folder)

from nexus import replayfile
from nexus.pipeline import load_match_from_file
from nexus.stats import ghost
from nexus.stats import teammoves as tm


def _walk(points, end=60):
    """[(t, metres from the spike)] -> a path straight towards it, one point per second."""
    out = []
    for t in range(end + 1):
        a = [p for p in points if p[0] <= t][-1]
        b = next((p for p in points if p[0] > t), None)
        m = a[1] if b is None else a[1] + (b[1] - a[1]) * (t - a[0]) / (b[0] - a[0])
        out.append([float(t), m * 100.0, 0.0])
    return out


def _round(side, plant_t=40, kills=(), team="Blue"):
    return NS(plant=NS(x=0.0, y=0.0, t_round_ms=plant_t * 1000, team="Red"), winning_team="Red",
              side_of=lambda t: side, kills=[NS(t_round_ms=t * 1000, victim_x=m * 100.0, victim_y=0.0) for t, m in kills])


def test_who_rotates_and_when():
    paths = {"quick": _walk([(0, 60), (31, 60), (40, 10)]),          # moves right after the contact at 30 s
             "late": _walk([(0, 60), (45, 60), (55, 10)]),
             "site": _walk([(0, 10)]),                               # was there all the time: no rotation
             "stays": _walk([(0, 60)]),
             "left": _walk([(0, 10), (21, 10), (29, 60)]),           # on the site early, gone when it was hit
             "going": _walk([(0, 90), (24, 90), (30, 60), (36, 10)])}
    r = tm.one_round(_round("defense", kills=[(5, 90), (30, 12)]), "Blue", paths)   # the kill at 5 s was far away
    assert set(r["rot"]) == {"quick", "late", "stays", "left", "going"}
    assert 1 < r["rot"]["quick"][0] < 4 and r["rot"]["quick"][2] == 1               # there before the plant at 40 s
    assert r["rot"]["late"][0] > 15 and r["rot"]["late"][2] == 0
    assert r["rot"]["stays"][:3] == [None, None, 0] and r["rot"]["going"][0] == 0.0
    assert r["left"] == ["left"]


def test_entry_order_and_what_stands_out():
    paths = {"a": _walk([(0, 60), (20, 10)]), "b": _walk([(0, 60), (25, 10)]), "c": _walk([(0, 60)])}
    r = tm.one_round(_round("attack"), "Red", paths)
    assert r["order"] == ["a", "b"]
    assert tm.one_round(_round("attack"), "Blue", paths) is None                     # not our plant
    assert tm.one_round(NS(plant=None), "Red", paths) is None
    d = tm.analyse([r] * 6, {"a": "Ann", "b": "Ben"}, {"b": ["Entry"]})
    assert [(x["name"], x["first"], x["avg"]) for x in d["entry"]] == [("Ann", 6, 1.0), ("Ben", 0, 2.0)]
    assert d["lines"] == [["Ben", "plays Entry but was first on the site in only 0 of 6 rounds."]]
    assert tm.analyse([], {}) is None


def test_from_a_replay_for_the_team_and_a_player(tmp_path, data, match, map_info):  # noqa: F811
    rdir, cache = tmp_path / "replays", tmp_path / "cache"
    replayfile._write(replayfile.data_file(rdir, match.match_id), fake_replay(match))
    (cache / "matches").mkdir(parents=True)
    shutil.copy(data["match"], cache / "matches" / f"{match.match_id}.json")
    assert ghost.build(rdir, cache, match.match_id, load_match_from_file, lambda *a: map_info)
    assert ghost.signature(cache)[0] == 1 and ghost.signature(tmp_path / "no") == [0, 0]
    me = match.find_player("adv1ce", "LFT")
    rounds, n = tm.gather([(match, me.team)], cache, lambda *a: map_info)
    assert n == 1 and rounds
    calls = []
    load = lambda f: calls.append(f) or load_match_from_file(f)  # noqa: E731
    rows = [{"match_id": match.match_id}]
    a = tm.for_player(rows, cache, me.puuid, load, lambda *a: map_info)
    b = tm.for_player(rows, cache, me.puuid, load, lambda *a: map_info)
    assert a == b == (rounds, 1) and len(calls) == 1                                 # read once
    assert tm.for_player([{"match_id": "none"}], cache, me.puuid, load, lambda *a: map_info) == ([], 0)
    json.dumps(rounds)
