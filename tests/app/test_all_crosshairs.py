"""5.21: every crosshair you have in VALORANT comes to Nexus (the Nexus app reads them from VALORANT's files): pick
one in the aim trainer; the drills on maps draw your crosshair like the game (crosshair.js), opening with the firing
error."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
from test_game_settings import PROFILES, game  # noqa: E402
from test_3d_comments_utility import _replay  # noqa: E402
from test_game_files import _game_app  # noqa: E402
from helpers import ADMIN_PW, add_profile, setup_admin  # noqa: E402,F401

from nexus import docstore as ds  # noqa: E402
from nexus.stats import gamesettings as gs  # noqa: E402

ROOT = Path(__file__).parents[2]
STATIC = ROOT / "nexus/web/static"
NODE = shutil.which("node")


def test_every_profile():
    three = {"currentProfile": 2, "profiles": [*PROFILES["profiles"], "broken", {"profileName": "Dot", "primary": {
        "color": {"r": 0, "g": 255, "b": 255}, "bDisplayCenterDot": True, "innerLines": {"bShowLines": False}}}]}
    g = gs.read(gs.clean(game(strings={"SavedCrosshairProfileData": json.dumps(three)})))
    assert [x["name"] for x in g["crosshairs"]] == ["Old", "Main", "Dot"]                 # one that isn't a crosshair: left out
    assert [x["current"] for x in g["crosshairs"]] == [False, False, False]               # the one in use (#3) is the broken one
    g = gs.read(gs.clean(game()))
    assert [x["current"] for x in g["crosshairs"]] == [False, True] and g["crosshairs"][1]["crosshair"] == g["crosshair"]
    assert g["crosshairs"][0]["crosshair"]["color"] == "#00ff00"
    assert gs.digest(g) == gs.digest(dict(g, crosshairs=[]))                              # only the one in use counts


def test_trainer_and_drills_get_them(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    _game_app(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    anon = app.test_client()
    token = anon.post("/api/companion/login", json={"username": "manuel", "password": ADMIN_PW, "device": "PC"}).get_json()["token"]
    assert anon.post(f"/api/companion/players/{pid}/game-settings", json=game(), headers={"Authorization": f"Bearer {token}"}).status_code == 200
    sr = app.extensions["nexus"]["stats"]
    tj = ds.read(sr.games(pid).path.parent / "trainer.json")
    assert [x["name"] for x in tj["game"]["crosshairs"]] == ["Old", "Main"]
    page = c.get(f"/profiles/{pid}/trainer").data.decode()
    boot = json.loads(page.split("window.NEXUS_TRAINER = ", 1)[1].split(";\n</script>", 1)[0])
    assert [x["name"] for x in boot["game_crosshairs"]] == ["Old", "Main"] and 'id="tr-xglist"' in page
    assert "2 crosshairs" in page and page.index("crosshair.js") < page.index("trainer.js")
    view = c.get(f"/profiles/{pid}/aim/walk/Testmap").data.decode()
    b = json.loads(view.split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])
    assert b["crosshair"]["color"] == "#ff0080"                                          # the trainer's, VALORANT's "Main"
    assert view.index("crosshair.js") < view.index("drill.js") and 'id="dr-o-myxh"' in view


@pytest.mark.skipif(not NODE, reason="needs node")
def test_drawn_like_the_game():
    out = subprocess.run([NODE, "-e", f"""
      const X = require({json.dumps(str(STATIC / "crosshair.js"))});
      const ctx = () => {{ const r = []; return {{r, fillRect: (...a) => r.push(a), set fillStyle(v) {{}}, set globalAlpha(v) {{}}}}; }};
      const x = {{color: '#ffffff', outline: false, ot: 1, oo: 0.5, dot: true, dt: 2, da: 1, inner: true, it: 2, il: 4, iv: 4, ig: false,
                 io: 3, ia: 1, outer: false, ot2: 2, ol: 2, ov: 2, og: false, oo2: 10, oa: 0.35}};
      const a = ctx(), b = ctx(), o = ctx();
      X.draw(a, x, 50, 50); X.draw(b, x, 50, 50, 1, 4); X.draw(o, {{...x, outline: true}}, 50, 50);
      console.log(JSON.stringify({{a: a.r, b: b.r, o: o.r.length, reach: X.reach(x)}}));
    """], capture_output=True, text=True, timeout=30)
    got = json.loads(out.stdout)
    assert len(got["a"]) == 5 and got["o"] == 10                                         # 4 lines and a dot (+ outlines)
    assert got["a"][0] == [53, 49, 4, 2] and got["a"][1] == [43, 49, 4, 2]               # right and left of the centre, 3 px gap
    assert got["b"][0] == [57, 49, 4, 2] and got["b"][1] == [39, 49, 4, 2] and got["b"][4] == got["a"][4]   # opened by 4; the dot stays
    assert got["reach"] == 9


def test_scripts():
    tj = (STATIC / "trainer.js").read_text()
    assert "const xDraw = (ctx, x, cx, cy, s = 1) => window.NexusCrosshair.draw(ctx, x, cx, cy, s);" in tj
    assert "function xGame()" in tj and "C.game_crosshairs" in tj
    js = (STATIC / "drill.js").read_text()
    for x in ("const XC = window.NexusCrosshair, MYXH = C.crosshair && XC ? C.crosshair : null;", "function myCrosshair(fe)",
              "if (myCrosshair(fe)) return;", "XC.draw(c, MYXH, R, R, 1, sp);", "'stretch', 'myxh'"):
        assert x in js, x


def test_sent_again_every_hour():
    """5.21.1: unchanged settings go to Nexus again after an hour (was a week)."""
    from nexus_desktop import sync
    assert sync.GAME_SETTINGS_RESEND_S == 3600


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Your VALORANT crosshairs", "in VALORANT", "Your crosshair (from VALORANT, or the one set in the Aim trainer)",
              "(pick one under Crosshair)", "# crosshairs"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 21, 0)
    assert "## 5.21.0" in (ROOT / "CHANGELOG.md").read_text()
