"""5.58: a strat on the 3D map (agents run between the steps at running speed), your real clutches as drills, who
stands where (and how those rounds went) in replay scouting, and round clips from the replay viewer."""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import UID, _replay  # noqa: E402
from helpers import add_profile, make_user, setup_admin  # noqa: E402,F401

from nexus.stats import clutches as cl  # noqa: E402
from nexus.stats import myspots as ms  # noqa: E402
from nexus.stats import replayprep as rp  # noqa: E402

ROOT = Path(__file__).parents[2]
STATIC = ROOT / "nexus" / "web" / "static"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(not NODE, reason="needs node")


def board():
    it = lambda i, t, x, y, **k: {"id": i, "t": t, "x": x, "y": y, **k}       # noqa: E731
    return {"steps": [
        {"name": "Setup", "items": [it("a", "agent", 100, 100, a="Jett"), it("b", "agent", 200, 100, a="Omen"),
                                    it("s1", "smoke", 300, 300, r=4)]},
        {"name": "Go", "call": "go A", "items": [it("a2", "agent", 100, 640, a="Jett", k="a"), it("b2", "agent", 200, 150, a="Omen", k="b"),
                                                 it("c", "agent", 500, 500, a="Jett", c="them"), it("p", "pen", 0, 0, pts=[[0, 0], [100, 100]]),
                                                 it("w", "wall", 10, 10, x2=50, y2=50)]}]}


def test_strat_in_3d(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    sid = store.create_strat(tid, me.id, "Lotus", "attack", "A split", board())
    assert f'href="/teams/{tid}/strats/{sid}/3d"' in c.get(f"/teams/{tid}/strats/{sid}").data.decode()
    page = c.get(f"/teams/{tid}/strats/{sid}/3d").data.decode()
    assert "strat3d.js" in page and "map3d.js" in page and 'id="s3-steps"' in page and "5.4 m/s" in page
    boot = json.loads(page.split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])
    assert boot["strat3d"] and boot["replay"] and boot["map"] == "Lotus" and len(boot["strat"]["steps"]) == 2
    assert boot["assets"]["map"]["m"] > 0 and boot["edit_url"] == f"/teams/{tid}/strats/{sid}"
    # another team's strat isn't yours
    other = make_user(app, c, "mate")
    assert other.get(f"/teams/{tid}/strats/{sid}/3d").status_code == 404
    js = (STATIC / "strat3d.js").read_text()
    assert "RUN = 5.4" in js and "setLayer" in js and "NM.motion" in js


@needs_node
def test_strat_timeline_in_node():
    harness = f"""
    const fs = require('fs');
    const els = {{}};
    const mk = id => (els[id] = els[id] || {{id, textContent: '', innerHTML: '', value: 'free', children: [],
      classList: {{toggle() {{}}}}, addEventListener() {{}}, appendChild(c) {{ this.children.push(c); }}, setPointerCapture() {{}}}});
    global.document = {{getElementById: mk, querySelectorAll: () => [], addEventListener() {{}}, createElement: () => ({{}})}};
    global.window = global; global.addEventListener = () => {{}};
    let layer = null;
    global.nexusMap3D = {{floorAt: () => 0.5, setLayer: l => {{ layer = l; }}, setOpt() {{}}, view() {{}}, map: () => null, anims() {{}}}};
    eval(fs.readFileSync({json.dumps(str(STATIC / 'motion.js'))}, 'utf8'));
    global.NEXUS_MAP3D = {{strat3d: true, assets: {{map: {{m: 10}}, agents: []}}, agents: {{Jett: 'u1', Omen: 'u2'}}, anims: null,
                         strat: {json.dumps(board())}}};
    eval(fs.readFileSync({json.dumps(str(STATIC / 'strat3d.js'))}, 'utf8'));
    layer.ready();
    const S = nexusStrat3D, out = {{state: S.state(), tracks: S.tracks()}};
    S.seek(0.5); out.start = layer.models().map(m => [m.key, +m.x.toFixed(1), +m.z.toFixed(1)]); out.obj0 = layer.objects().length;
    S.seek(6.2); out.mid = layer.models().map(m => [m.key, +m.x.toFixed(1), +m.z.toFixed(1)]);
    S.seek(11.3); out.end = layer.models().map(m => [m.key, +m.x.toFixed(1), +m.z.toFixed(1)]); out.obj1 = layer.objects().length;
    out.cap = els['s3-cap'].innerHTML;
    console.log(JSON.stringify(out));
    """
    got = json.loads(subprocess.run([NODE, "-e", harness], capture_output=True, text=True, timeout=30).stdout)
    # Jett runs 54 m (board 100 -> 640 at 10 units a metre): 10 s at 5.4 m/s, after 1.2 s on the first step
    assert got["state"]["tracks"] == 3 and got["state"]["built"] and abs(got["state"]["end"] - (1.2 + 10 + 2.4)) < 0.01
    assert [t["agent"] for t in got["tracks"]] == ["Jett", "Omen", "Jett"] and got["tracks"][2]["c"] == "them"
    assert got["start"] == [["s0", 10.0, 10.0], ["s1", 20.0, 10.0]] and got["obj0"] == 1      # the smoke
    assert got["mid"][0] == ["s0", 10.0, 37.0]                                                 # half way
    assert got["end"] == [["s0", 10.0, 64.0], ["s1", 20.0, 15.0], ["s2", 50.0, 50.0]] and got["obj1"] == 0
    assert "2/2 · Go" in got["cap"] and "go A" in got["cap"] and "10.0 s from the step before" in got["cap"]


def _path(pts):
    return [[t, x, 0.0, z, 0.0] for t, x, z in pts]


def test_clutch_situation():
    players = [{"i": 0, "ours": True}, {"i": 1, "ours": True}, {"i": 2, "ours": False}, {"i": 3, "ours": False}, {"i": 4, "ours": False}]
    paths = {0: _path([(0, 0, 0), (30, 0, 0)]), 1: _path([(0, 5, 0), (10, 5, 0)]),
             2: _path([(0, 0, -40), (14, 0, -30), (20, 0, -10)]),      # comes at you: rushes
             3: _path([(0, 15, 0), (30, 15, 0)]),                       # 15 m away, stays: peeks
             4: _path([(0, 50, 50), (30, 50, 50)])}                     # far: holds
    kills = [{"t": 5, "victim": 4, "killer": 0}, {"t": 12, "victim": 1, "killer": 3}]
    rv = {"paths": paths, "kills": kills}
    s = cl.situation(rv, players, 0)
    assert s["t"] == 12 and s["x"] == 2 and s["stand"] == [0.0, 0.0, 0.0]
    roles = {e["i"]: e["role"] for e in s["enemies"]}
    assert roles == {2: "rush", 3: "peek"}
    e2 = next(e for e in s["enemies"] if e["i"] == 2)
    assert abs(e2["yaw"] - math.atan2(0 - 0, -(0 - e2["p"][2]))) < 1e-3                       # he faces you
    assert cl.situation(rv, players, 1) is None                       # he died before he was alone
    assert cl.situation({"paths": paths, "kills": kills[:1]}, players, 0) is None             # never alone
    assert cl.situation({"paths": paths, "kills": [{"t": 1, "victim": 0}]}, players, 0) is None
    spot = cl.spot_of(s, "Ascent", cl.name_of(s, "Ascent", 14, True))
    assert spot["name"] == "Clutch 1v2 · Ascent R14 (won)"
    clean = ms.clean(spot, ["Ascent"])
    assert clean is not None and len(clean["bots"]) == 2 and {b["role"] for b in clean["bots"]} == {"rush", "peek"}
    assert cl.name_of(s, "Bind", 3, False).endswith("(lost)") and cl.at([], 1) is None


def test_clutches_page(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    assert "Clutches" in c.get(f"/profiles/{pid}/aim/maps").data.decode()
    page = c.get(f"/profiles/{pid}/aim/clutches").data.decode()
    assert "Clutches" in page and "last one alive" in page
    store = app.extensions["nexus"]["store"]
    sd = app.extensions["nexus"]["stats"].games(pid).path.parent
    cache = cl.read_cache(sd)
    assert UID.lower() in cache and isinstance(cache[UID.lower()]["clutches"], list)
    for x in cache[UID.lower()]["clutches"]:
        assert x["x"] >= 1 and x["enemies"] and len(x["stand"]) == 3
    # no 3D map of it here (the game's files aren't on this server): nothing to play
    rnd = cache[UID.lower()]["clutches"][0]["round"] if cache[UID.lower()]["clutches"] else 0
    assert c.post(f"/profiles/{pid}/aim/clutches/{UID}/{rnd}").status_code == 404
    assert c.post(f"/profiles/{pid}/aim/clutches/not-a-match/1").status_code == 404
    assert store is not None


def test_defaults_in_scouting():
    def ex(mid, rounds):
        roster = {"p1": {"name": "Ka", "team": "Blue", "agent": "Sova"}, "p2": {"name": "Obi", "team": "Blue", "agent": "Omen"},
                  "e1": {"name": "X", "team": "Red", "agent": "Jett"}}
        return {"map": "Ascent", "roster": roster, "rounds": rounds}
    rounds = []
    for n in range(12):
        ka_at_a = n < 8
        rounds.append({"n": n + 1, "team": "Blue", "side": "defense", "won": int(ka_at_a and n % 4 != 0), "plant": "",
                       "at": {"20": [["Sova", "A", "A Main" if ka_at_a else "Mid", 100, 100], ["Omen", "B", "B Site", 500, 500]]},
                       "util": []})
    a = rp.analyse({"m1": ex("m1", rounds)}, {"p1", "p2"})
    d = a["Ascent"]["defense"]
    ka = next(p for p in d["players"] if p["name"] == "Ka")
    assert ka["rounds"] == 12 and ka["spots"][0]["area"] == "A Main" and ka["usual_n"] == 8 and ka["usual_won"] == 6
    assert ka["other_n"] == 4 and ka["other_won"] == 0
    assert d["setup_won"]["A 1 · B 1"] == 6 and d["setups"][0][0] == "A 1 · B 1"
    h = rp.hints(a, min_rounds=4)
    assert any("with Ka at A Main 6 of 8 rounds won, elsewhere 0 of 4" in x for x in h)


def test_round_clips(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/replay/{UID}").data.decode()
    assert 'id="rv-clip"' in page and 'id="rv-clip-dl"' in page and "8 s before this moment" in page
    js = (STATIC / "replay.js").read_text()
    assert "MediaRecorder" in js and "captureStream" in js and "clipFrame()" in js and "CLIP_BEFORE = 8" in js


@needs_node
def test_walk_the_route_in_node():
    """5.61: walk an agent's route yourself: the steps tick off as you reach them, then your time and how far off."""
    harness = f"""
    const fs = require('fs');
    const els = {{}};
    const mk = id => (els[id] = els[id] || {{id, textContent: '', innerHTML: '', value: id === 's3-walk' ? '0' : 'free', children: [],
      classList: {{toggle() {{}}}}, addEventListener() {{}}, appendChild(c) {{ this.children.push(c); }}, setPointerCapture() {{}},
      requestPointerLock() {{ global.document.pointerLockElement = this; }}}});
    global.document = {{getElementById: mk, querySelectorAll: () => [], addEventListener() {{}}, createElement: () => ({{}}),
                        pointerLockElement: null, exitPointerLock() {{ this.pointerLockElement = null; }}}};
    global.window = global; global.addEventListener = () => {{}};
    global.localStorage = {{getItem: () => null, setItem() {{}}}};
    let layer = null;
    const me = {{x: 0, y: 0, z: 0, yaw: 0, pitch: 0}};
    global.nexusMap3D = {{floorAt: () => 0.5, setLayer: l => {{ layer = l; }}, setOpt() {{}}, map: () => null, anims() {{}},
      view: o => Object.assign(me, o), state: () => ({{me}}),
      step: (dt, ks) => {{ if (ks.includes('KeyW')) {{ me.x += Math.sin(me.yaw) * 5.4 * dt; me.z -= Math.cos(me.yaw) * 5.4 * dt; }} }}}};
    eval(fs.readFileSync({json.dumps(str(STATIC / 'motion.js'))}, 'utf8'));
    global.NEXUS_MAP3D = {{strat3d: true, assets: {{map: {{m: 10}}, agents: []}}, agents: {{}}, anims: null, edit_url: '/x',
                         strat: {json.dumps(board())}}};
    eval(fs.readFileSync({json.dumps(str(STATIC / 'strat3d.js'))}, 'utf8'));
    layer.ready();
    const S = nexusStrat3D;
    S.walkStart();
    const cv = els['m3-canvas']; global.document.pointerLockElement = cv;
    const w0 = S.walk();
    layer.tick(0.05);                                    // no key yet: nothing moved, no time
    const w1 = S.walk();
    S.press('KeyW');                                     // run straight at the next step (the route goes down the map)
    for (let i = 0; i < 400 && S.walk().on; i++) layer.tick(0.05);
    const out = {{start: w0, still: w1, end: S.walk(), off: S.offRoute(0, 13, 30), msg: els['s3-walk-res'].textContent}};
    console.log(JSON.stringify(out));
    """
    got = json.loads(subprocess.run([NODE, "-e", harness], capture_output=True, text=True, timeout=30).stdout)
    assert got["start"]["on"] and got["start"]["next"] == 1 and got["still"]["t"] == 0         # nothing moved: no time yet
    res = got["end"]["res"]
    assert not got["end"]["on"] and res and abs(res["ideal"] - 10.0) < 0.01                     # 54 m at 5.4 m/s
    assert 9.0 < res["t"] < 10.1 and res["max"] < 0.01                                           # reached 1.5 m early, on the line
    assert "Done" in got["msg"] and "off the route" in got["msg"]
    assert abs(got["off"] - 3.0) < 1e-6                                                         # 3 m beside the route
