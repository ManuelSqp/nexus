"""4.87: your target colours: the trainer's spheres, the enemies (agent targets, the 3D map drills) and the
don't-shoot targets, picked in the trainer's crosshair panel (stats/trainer.clean_targets, trainer.js, drill.js)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import _replay  # noqa: E402
from test_game_files import _game_app  # noqa: E402
from test_general_drills import _spots  # noqa: E402
from helpers import add_profile, setup_admin  # noqa: E402,F401

from nexus.stats import trainer as tr  # noqa: E402

ROOT = Path(__file__).parents[2]
TJ = (ROOT / "nexus/web/static/trainer.js").read_text()
DJ = (ROOT / "nexus/web/static/drill.js").read_text()


def test_clean():
    assert tr.clean_targets({"color": "#F2E63C", "enemy": "red", "bad": "#12345", "x": "#ffffff"}) == {"color": "#f2e63c"}
    assert tr.clean_targets({}) == {} and tr.clean_targets("x") is None
    assert tr.clean_setup({"targets": {"color": "#b44dff"}})["targets"] == {"color": "#b44dff"}
    assert "targets" not in tr.clean_setup({"sens": 0.4})
    assert [n for n, _ in tr.TARGET_PRESETS][:3] == ["Red", "Yellow", "Purple"]
    assert tr.TARGET_DEFAULTS["color"] == tr.TARGET_PRESETS[0][1]


def test_pages(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    _game_app(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    r = c.post(f"/profiles/{pid}/trainer/setup", json={"targets": {"color": "#f2e63c", "enemy": "#b44dff"}})
    assert r.status_code == 200 and r.get_json()["setup"]["targets"] == {"color": "#f2e63c", "enemy": "#b44dff"}
    page = c.get(f"/profiles/{pid}/trainer").data.decode()
    assert 'id="tr-tcols"' in page and 'data-c="#f2e63c"' in page and "Target colours" in page
    boot = json.loads(page.split("window.NEXUS_TRAINER = ", 1)[1].split(";\n</script>", 1)[0])
    assert boot["targets"] == {"color": "#f2e63c", "enemy": "#b44dff"} and boot["target_defaults"]["bad"] == "#4d9ef2"
    # back to the defaults: an empty set
    assert c.post(f"/profiles/{pid}/trainer/setup", json={"targets": {}}).get_json()["setup"]["targets"] == {}
    c.post(f"/profiles/{pid}/trainer/setup", json={"targets": {"enemy": "#f2e63c"}})
    _spots(c, pid)
    r = c.get(f"/profiles/{pid}/aim/lineups/record?map=testmap&agent=Sova&ability=Q&name=x")
    page = c.get(r.headers["Location"]).data.decode()
    boot = json.loads(page.split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])
    assert boot["targets"] == {"enemy": "#f2e63c"}                      # the 3D map drills get them too


def test_js():
    for x in ("let tcols = Object.assign({}, TDEF, C.targets || {});", "const tc = tg.bad ? BAD : tg.col || (on ? TARGET_ON : TARGET);",
              "body: JSON.stringify({targets: mine})", "Targets and don\\'t-shoot targets look alike"):
        assert x in TJ, x
    assert TJ.index("let tcols") < TJ.index("const tBox = $('tr-tcols')")          # declared before it's used
    assert "const ENEMY = hexRgb((C.targets || {}).enemy) || [0.86, 0.3, 0.36];" in DJ and "col: on ? HEAD_ON" in DJ


def test_german_and_version():
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Target colours", "Targets", "Enemies (agent targets, 3D map drills)", "Don't shoot", "Default colours", "Yellow", "Purple",
              "Targets and don't-shoot targets look alike: pick colours further apart."):
        assert k in de, k
    assert not any("ß" in v for v in de.values())
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 87)
    assert "## 4.87" in (ROOT / "CHANGELOG.md").read_text()
    assert f"**Version {nexus.__version__}**" in (ROOT / "README.md").read_text()
