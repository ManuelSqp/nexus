"""5.17: the guns in the drills on maps feel like guns (gunfeel.js): recoil and spray, first-shot accuracy, the error
from moving, counter-strafing, and the gun in your hand."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.stats import drills as dr

ROOT = Path(__file__).parents[2]
STATIC = ROOT / "nexus/web/static"
GF = STATIC / "gunfeel.js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(not NODE, reason="needs node")


def run(code: str):
    out = subprocess.run([NODE, "-e", f"const GF = require({json.dumps(str(GF))});\n{code}"], capture_output=True,
                         text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
def test_every_gun_has_a_pattern():
    got = run("console.log(JSON.stringify({kind: GF.KIND, pat: Object.keys(GF.PATTERNS), kinds: Object.keys(GF.MOVE)}))")
    for name in dr.GUNS:
        assert name in got["kind"] and name in got["pat"], name
        assert got["kind"][name] in got["kinds"]


@needs_node
def test_first_bullet_spray_and_settling():
    got = run("""
      const r = {};
      r.first = GF.shot('Vandal', {n: 0, speed: 0}, () => 0.999);
      r.firstCone = GF.cone('Vandal', {n: 0, speed: 0}).cone;
      r.spray = [0, 1, 2, 3, 5, 9, 12, 20].map(n => GF.spray('Vandal', n));
      r.phantom2 = GF.spray('Phantom', 2);
      r.held = GF.settle(6, 1 / 9.75, 'Vandal', 1 / 9.75);              // the trigger held: the spray goes on
      r.half = GF.settle(6, 1.5 / 9.75 + 0.175, 'Vandal', 1 / 9.75);    // half the settling time after that
      r.reset = GF.settle(6, 0.6, 'Vandal', 1 / 9.75);                  // let go long enough: a first bullet again
      r.rides = [GF.rides('Vandal', 0), GF.rides('Vandal', 4.5)];
      r.adsVandal = GF.cone('Vandal', {n: 0, ads: true}).cone;
      r.op = [GF.cone('Operator', {n: 0}).cone, GF.cone('Operator', {n: 0, ads: true}).cone];
      console.log(JSON.stringify(r));
    """)
    f = got["first"]
    assert f["parts"]["recoil"] == 0 and f["parts"]["move"] == 0 and abs(got["firstCone"] - 0.25) < 1e-9
    assert (f["right"] ** 2 + f["up"] ** 2) ** 0.5 <= 0.25 + 1e-9                  # the first bullet: inside its cone
    sp = got["spray"]
    assert sp[0] == sp[1] == sp[2] == [0, 0]                                       # the Vandal's first three go straight
    assert abs(sp[3][1] - 0.6) < 1e-9 and abs(sp[4][1] - 1.8) < 1e-9 and sp[5][1] < 5.5 + 1e-9
    assert sp[6][1] == 5.5 and sp[7][1] == 5.5 and abs(sp[6][0]) <= 1.2 and any(abs(x[0]) > 0.3 for x in sp[6:])
    assert got["phantom2"][1] > 0                                                   # the Phantom climbs sooner
    assert got["held"] == 6 and 2.5 < got["half"] < 3.5 and got["reset"] == 0
    assert got["rides"][0] == [0, 0] and abs(got["rides"][1][1] - (1.2 + 1.8) / 2) < 1e-9
    assert abs(got["adsVandal"] - 0.16) < 1e-9
    assert got["op"][0] == 5 and got["op"][1] == 0                                  # an Operator: exact only scoped


@needs_node
def test_moving_and_crouching():
    got = run("""
      console.log(JSON.stringify({
        walk: GF.moveError('Vandal', 1.7), run: GF.moveError('Vandal', 6.75), mid: GF.moveError('Vandal', 4),
        smg: GF.moveError('Spectre', 4), crouch: GF.moveError('Vandal', 4, true),
        shot: GF.shot('Vandal', {n: 0, speed: 6.75}, () => 0).parts}));
    """)
    assert got["walk"] == 0 and abs(got["run"] - 6.0) < 1e-9 and 0 < got["mid"] < 6
    assert got["smg"] < got["mid"] and got["crouch"] < got["mid"]
    assert abs(got["shot"]["move"] - 6.0) < 1e-9


@needs_node
def test_spray_stats():
    got = run("""
      const log = [{n: 0, part: 'head'}, {n: 0, part: 'miss'}, {n: 1, part: 'body'}, {n: 3, part: 'miss'},
                   {n: 4, part: 'miss'}, {n: 7, part: 'legs'}, null];
      console.log(JSON.stringify([GF.sprayStats(log), GF.sprayStats([])]));
    """)
    s, empty = got
    assert s["first"] == {"n": 2, "hit": 50, "head": 50} and s["early"] == {"n": 2, "hit": 50, "head": 0}
    assert s["late"] == {"n": 2, "hit": 50, "head": 0}
    assert empty["first"] == {"n": 0, "hit": None, "head": None}


@needs_node
def test_the_gun_in_your_hand():
    got = run("""
      const mean = gs => { let x = 0, n = 0; for (const g of gs) for (let i = 0; i < g.P.length; i += 3) { x += g.P[i]; n++; } return x / n; };
      const all = ['Vandal', 'Spectre', 'Classic', 'Judge', 'Operator', 'Odin'].map(n => GF.posed(n));
      const r = GF.posed('Vandal'), l = GF.posed('Vandal', {left: true}), a = GF.posed('Vandal', {ads: 1});
      const kicked = GF.posed('Vandal', {up: 10, back: 0.05});
      const zs = gs => gs.flatMap(g => g.P.filter((v, i) => i % 3 === 1));
      console.log(JSON.stringify({ok: all.every(gs => gs.length >= 2 && gs.every(g => g.P.length % 9 === 0 && g.P.length === g.N.length)),
                                  right: mean(r), left: mean(l), ads: mean(a), ahead: Math.max(...zs(r)), kick: Math.max(...zs(kicked)),
                                  kicks: Object.keys(GF.KIND).every(n => GF.kick(n).back > 0)}));
    """)
    assert got["ok"] and got["kicks"]
    assert got["right"] > 0.05 and abs(got["left"] + got["right"]) < 1e-6 and abs(got["ads"]) < got["right"]
    assert got["ahead"] < 0 and got["kick"] > got["ahead"]                         # in front of you; a kick comes back


def test_drill_uses_it():
    js = (STATIC / "drill.js").read_text()
    for x in ("GF = window.NexusGunFeel", "GF.settle(S.spray, now - S.lastShot, gun.name, 1 / gun.rate)",
              "err = GF.shot(gun.name, {n: S.spray, speed: sp, crouch: S.me.crouch, ads: S.ads})",
              "d = GF.aimed(S.yaw, S.pitch, err.right, err.up);", "COUNTER = 90", "const a = counter ? COUNTER :",
              "function viewmodel()", "V().setLayer({tick, models, objects, radar, viewmodel,", "function xhair()",
              "function aimOff()", "S.shotLog.push(", "GF.sprayStats(S.shotLog)", "'by counter-strafing'",
              "const SHARED = ['heads', 'replay', 'gun', 'left', 'fe'];"):
        assert x in js, x
    m3 = (STATIC / "map3d.js").read_text()
    assert "function drawViewmodel(vm, asp)" in m3 and "if (layer && layer.viewmodel) drawViewmodel(" in m3
    assert m3.index("drawObjects(layer.objects())") < m3.index("drawViewmodel(layer.viewmodel()")   # drawn last
    html = (ROOT / "nexus/web/templates/drill_view.html").read_text()
    assert html.index("gunfeel.js") < html.index("drill.js") and 'id="dr-xh"' in html
    for k in ("dr-o-gun", "dr-o-left", "dr-o-fe"):
        assert f'id="{k}"' in html


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Show your gun in your hand", "Left-handed", "Crosshair shows the firing error", "by counter-strafing",
              "Hits by bullet", "first bullet", "bullets 2–4", "bullet 5 and on", "Your gun"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 17, 0)
    assert "## 5.17.0" in (ROOT / "CHANGELOG.md").read_text()
