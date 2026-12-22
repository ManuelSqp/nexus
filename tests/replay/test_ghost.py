"""5.125: the ghost run."""
import json

from nexus import replayfile
from nexus.stats import ghost
from test_replay_files import data, fake_replay, map_info, match  # noqa: F401 (fixtures from the same folder)


def _g(p, m="m1", r=0, side="attack", won=1, tier="Diamond", cls="Duelist", agent="Jett", start=(0.2, 0.8),
       at=None, died=None, kills=()):
    path = [[float(t), round(start[0] + 0.01 * t, 4), round(start[1] - 0.01 * t, 4)] for t in range(0, 40)]
    return {"m": m, "r": r, "p": p, "map": "Bind", "side": side, "won": won, "tier": tier, "agent": agent, "cls": cls,
            "path": path, "at": at or {}, "died": died, "kills": list(kills), "date": "2026-12-10"}


def test_find_prefers_same_start_role_and_rank():
    me = _g("me", won=0, at={"10": "A Short", "20": "A Bath"}, died=25)
    pool = [me,
            _g("x1", start=(0.6, 0.2)),                                  # another start
            _g("x2", won=0),                                             # lost
            _g("x3", side="defense"),                                    # other side
            _g("x4", tier="Iron"),                                       # far from my rank
            _g("x5", cls="Controller", agent="Omen", start=(0.205, 0.8)),
            _g("x6", start=(0.21, 0.8), at={"10": "A Short", "20": "A Lobby"}, kills=[[18.0, 0.3, 0.7]])]
    g = ghost.find(me, pool, "Diamond")
    assert g["p"] == "x6" and g["gap"] < 0.02                          # same role beats a slightly closer start
    rows = ghost.compare(me, g)
    assert rows[0] == {"t": 10, "you": "A Short", "ghost": "A Short", "same": True}
    assert rows[1] == {"t": 20, "you": "A Bath", "ghost": "A Lobby", "same": False}
    assert any(r["you"] == "dead" for r in rows)                      # you died at 25 s
    assert ghost.find(_g("me", side="defense", won=0), pool[:2], "Diamond") is None
    assert [x["p"] for x in ghost.my_rounds(pool, "me")] == ["me"]


def test_index_from_a_replay(tmp_path, data, match, map_info):  # noqa: F811 (fixtures)
    rdir, cache = tmp_path / "replays", tmp_path / "cache"
    replayfile._write(replayfile.data_file(rdir, match.match_id), fake_replay(match))
    (cache / "matches").mkdir(parents=True)
    import shutil
    shutil.copy(data["match"], cache / "matches" / f"{match.match_id}.json")
    from nexus.pipeline import load_match_from_file
    rounds = ghost.build(rdir, cache, match.match_id, load_match_from_file, lambda *a: map_info, lambda a: "Duelist")
    me = match.find_player("adv1ce", "LFT").puuid
    mine = [g for g in rounds if g["p"] == me]
    assert len(mine) == len(match.rounds) and all(0 <= p[1] <= 1.5 and len(p) == 3 for p in mine[0]["path"])
    assert all(g["won"] in (0, 1) and g["side"] in ("attack", "defense") for g in rounds)
    assert ghost.index_file(cache, match.match_id).exists() and ghost.all_rounds(cache)
    assert ghost.refresh(rdir, cache, load_match_from_file, lambda *a: map_info) == 0      # already indexed


def test_page(app):
    from helpers import add_profile, setup_admin
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    assert "No rounds of yours" in c.get(f"/profiles/{pid}/ghost").data.decode()
    sr = app.extensions["nexus"]["stats"]
    g = sr.games(pid)
    d = g.load()
    d["puuid"] = "me"
    g.save(d)
    cache = store.data_dir / "cache" / ghost.DIR
    cache.mkdir(parents=True, exist_ok=True)
    me = _g("me", won=0, at={"10": "A Short"})
    (cache / "m1.json").write_text(json.dumps({"v": ghost.VERSION, "rounds": [me, _g("x6", start=(0.21, 0.8), at={"10": "A Long"})]}))
    page = c.get(f"/profiles/{pid}/ghost").data.decode()
    assert "Ghost: a Diamond Jett who won this round" in page and "A Long" in page and 'id="gh-you"' in page
    assert 'aria-label="Improve"' in page and "Ghost run" in page


def test_openings_and_what_works():
    """5.141.0: where your rounds start, per map and side; a verdict only from 6 rounds on both sides."""
    a = {"10": "A Short", "20": "A Bath"}
    b = {"10": "B Long", "20": "B Hall"}
    pool = [_g("me", r=i, at=a, won=int(i < 5)) for i in range(6)] + [_g("me", r=9 + i, at=b, won=int(i < 1)) for i in range(6)]
    pool += [_g("me", r=30, at={"10": "Mid"}, died=15.0, won=0), _g("x", at=a), _g("me", r=31, at={"10": "Mid"})]     # no 20 s and alive: skipped
    o = ghost.openings(pool, "me")
    assert len(o) == 1 and o[0]["rounds"] == 13 and o[0]["map"] == "Bind"
    by = {(x["a"], x["b"]): x for x in o[0]["routes"]}
    assert by[("A Short", "A Bath")]["verdict"] == "good" and by[("B Long", "B Hall")]["verdict"] == "bad"
    assert by[("Mid", "")]["early"] == 1 and by[("Mid", "")]["verdict"] == ""
    assert ghost.openings(pool, "nobody") == []


def test_two_of_your_own_rounds(app):
    """5.141.0: ?with= another round of yours on the same map and side instead of the ghost."""
    from helpers import add_profile, setup_admin
    c = setup_admin(app)
    pid = add_profile(c)
    sr = app.extensions["nexus"]["stats"]
    g = sr.games(pid)
    d = g.load()
    d["puuid"] = "me"
    g.path.parent.mkdir(parents=True, exist_ok=True)
    g.save(d)
    f = ghost.index_file(app.extensions["nexus"]["store"].data_dir / "cache", "m1")
    f.parent.mkdir(parents=True, exist_ok=True)
    rounds = [_g("me", r=0, won=0, at={"10": "A Short"}), _g("me", r=1, won=1, at={"10": "Mid"}), _g("me", r=2, side="defense")]
    f.write_text(json.dumps({"v": ghost.VERSION, "rounds": rounds}))
    page = c.get(f"/profiles/{pid}/ghost?k=m1:0&with=m1:1").get_data(as_text=True)
    assert "Your other round (Jett, won" in page and "The other" in page and "My round:" in page
    assert 'value="m1:2" ' not in page.split('id="ghw"')[1].split("</select>")[0]          # another side: not offered
    assert "Your other round" not in c.get(f"/profiles/{pid}/ghost?k=m1:0&with=m1:2").get_data(as_text=True)
