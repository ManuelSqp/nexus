"""5.18: the drills' live error graph (why each miss happened), the FPS meter with 1 % lows, video settings (render
scale, 4:3 stretched, the gun's field of view) and your sensitivity from other games."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from helpers import add_profile, setup_admin  # noqa: E402,F401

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
def test_why_a_shot_missed():
    got = run("""
      const shots = [
        {part: 'head', off: 0.1, cone: 0.25, recoil: 0, move: 0, spread: 0, base: 0.25},       // a hit
        {part: 'miss', off: 8, cone: 0.25, recoil: 0, move: 0, spread: 0, base: 0.25},         // nowhere near him
        {part: 'miss', off: 0.5, cone: 4.5, recoil: 0, move: 4.2, spread: 0.05, base: 0.25},   // on him, but running
        {part: 'miss', off: 0.8, cone: 1.2, recoil: 4.6, move: 0, spread: 0.9, base: 0.25},    // on him, deep in a spray
        {part: 'miss', off: null, cone: 0.25, recoil: 0, move: 0, spread: 0, base: 0.25},      // nobody in view
        {part: 'miss', off: 5, cone: 0.3, recoil: 4.6, move: 0, spread: 0.05, base: 0.25}];    // the spray took it there
      console.log(JSON.stringify({why: shots.map(GF.why), share: GF.whyShare(shots.concat([null]))}));
    """)
    assert got["why"] == [None, "aim", "moving", "spray", None, "spray"]
    assert got["share"] == {"shots": 6, "hits": 1, "aim": 1, "moving": 1, "spray": 2}


@needs_node
def test_frames_fov_and_sensitivity():
    got = run("""
      const frames = Array(99).fill(1000 / 144).concat([40]);          // 144 fps with one hitch of 40 ms
      console.log(JSON.stringify({
        f: GF.fpsStats(frames), none: GF.fpsStats([]),
        v169: GF.vfov(103, 16 / 9), v43: GF.vfov(103, 4 / 3), back: GF.hfov(GF.vfov(103, 4 / 3), 4 / 3),
        cs: GF.convert(1.5, 'cs2'), ow: GF.convert(5, 'overwatch'), fn: GF.convert(5.941, 'fortnite'), back2: GF.convert(0.471, 'valorant', 'cs2'),
        bad: [GF.convert(0, 'cs2'), GF.convert(1, 'nogame')], cm: GF.cm360(0.4, 800), games: GF.GAMES.map(g => g[0]).every(k => GF.YAW[k] > 0)}));
    """)
    assert got["f"]["low1"] == 25 and 125 < got["f"]["fps"] < 144 and got["f"]["worst"] == 40
    assert got["none"] == {"fps": None, "low1": None, "worst": None}
    assert abs(got["v169"] - 70.53) < 0.01 and abs(got["v43"] - 86.63) < 0.01 and abs(got["back"] - 103) < 1e-9
    assert got["cs"] == 0.471 and got["ow"] == 0.471 and got["fn"] == 0.471 and got["back2"] == 1.499
    assert got["bad"] == [None, None] and got["cm"] == 40.8 and got["games"]


def test_drill_page_parts():
    js = (STATIC / "drill.js").read_text()
    for x in ("function errGraph()", "function fpsMeter()", "GF.whyShare(S.shotLog)", "GF.fpsStats(S.frames.slice(-360))",
              "const vfovNow = () => (opt.stretch && GF ? GF.vfov(103, 4 / 3) : VFOV);",
              "const screen = () => ({aspect: opt.stretch ? 4 / 3 : 0, res: opt.res || 1});", "fov: vfovNow() / zoom(), ...screen()",
              "'Why you missed'", "out.miss_aim = w.aim;", "fov: opt.vmfov || 68", "'graph', 'fps', 'res', 'stretch', 'vmfov'"):
        assert x in js, x
    m3 = (STATIC / "map3d.js").read_text()
    assert "(window.devicePixelRatio || 1) * (me.res || 1)" in m3 and "me.aspect || w / h" in m3
    html = (ROOT / "nexus/web/templates/drill_view.html").read_text()
    for k in ("dr-err", "dr-fps", "dr-o-graph", "dr-o-vmfov", "dr-o-res", "dr-o-stretch", "dr-o-fps"):
        assert f'id="{k}"' in html, k
    css = (STATIC / "drills.css").read_text()
    assert ".m3-stage canvas.dr-err{" in css                  # beats map3d.css's full-size canvases


def test_trainer_converts_your_sensitivity(app):  # noqa: F811
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/trainer").data.decode()
    assert 'id="tr-conv-game"' in page and 'id="tr-conv-use"' in page
    assert page.index("gunfeel.js") < page.index("trainer.js")
    tj = (STATIC / "trainer.js").read_text()
    assert "GF.convert(parseFloat(inp.value), sel.value)" in tj and "sensIn.value = String(v); saveSetup();" in tj


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Why you missed", "Misses", "Live error graph (why you miss)", "Render scale", "Video", "Frame rate",
              "4:3 stretched (103° across, like the game)", "Show frames per second (and 1 % lows)", "Gun field of view",
              "Your sensitivity from another game", "Use it", "Its sensitivity"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 18, 0)
    assert "## 5.18.0" in (ROOT / "CHANGELOG.md").read_text()
