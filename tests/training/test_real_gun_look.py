"""5.22: the game's own gun in your hand in the drills (its model from the server, the boxes until then), enemies
drawn with a glow in your highlight colour, and the enemies' gun numbers kept apart from the guns' models (with the
game's files on the server, C.guns holds the models' addresses: "they shoot back" read their numbers from there)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import _replay  # noqa: E402
from test_game_files import _game_app  # noqa: E402
from helpers import add_profile, setup_admin  # noqa: E402,F401

ROOT = Path(__file__).parents[2]
STATIC = ROOT / "nexus/web/static"


def test_gun_numbers_apart_from_the_models(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    _game_app(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    view = c.get(f"/profiles/{pid}/aim/walk/Testmap").data.decode()
    b = json.loads(view.split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])
    assert b["gun_stats"]["Vandal"]["rate"] == 9.75 and b["gun_stats"]["Vandal"]["head"] == 160
    assert all(isinstance(v, str) for v in b["guns"].values())                        # the models' addresses (or none)
    src = (ROOT / "nexus/web/drills.py").read_text()
    assert src.count('"gun_stats": {n: dr.gun(n) for n in dr.GUNS}') == 5               # every drill page
    assert 'id="dr-o-solid"' in view


def test_scripts():
    js = (STATIC / "drill.js").read_text()
    for x in ("const GUN_STATS = C.gun_stats || {};", "const wpn = GUN_STATS[f.weapon] || gun;",
              "gun: typeof (C.guns || {})[gun.name] === 'string' ? C.guns[gun.name] : null, pose,",
              "const enemyLook = () => (opt.solid ? {col: ENEMY} : {col: BODY, rim: ENEMY, rimk: 1.6});", "...enemyLook()",
              "'myxh', 'solid']"):
        assert x in js, x
    assert "(C.guns || {})[f.weapon] || gun" not in js
    m3 = (STATIC / "map3d.js").read_text()
    for x in ("function gunGroups(vm)", "const groups = gunGroups(vm) || vm.groups;", "uniform vec3 rimc; uniform float rimk;",
              "gl_FragColor = vec4(col * d + rimc * rim * rimk, alpha);", "gl.uniform3fv(aloc.rimc, o.rim || [1, 1, 1]);",
              "m.cpu.tri = head.u32"):
        assert x in m3, x


def test_full_detail_and_placed():
    """5.22.1: the gun keeps every triangle (the 2 cm weld made junk of it) with its magazine; agents are finer."""
    from nexus.stats import agentmesh as am
    assert am.GUN_VERSION == 2 and am.GUN_TRIS >= 8000 and am.VERSION == 2 and am.TARGET_TRIS >= 20000 and am.AGENT_WELD <= 0.002
    js = (STATIC / "drill.js").read_text()
    assert "const pose = {x: 0.22 * (1 - a) * hand + bobX, y: -0.22 * (1 - a) - 0.012 * a + bobY, z: -0.55 + 0.27 * a + S.kick.back," in js
    assert "yaw: 0.3 * (1 - a) * hand" in js and "vmTune: o => Object.assign(VM_TUNE, o || {})" in js


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    k = "Enemies in one solid colour (instead of glowing in your highlight colour)"
    assert k in de and "ß" not in de[k]
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 22, 0)
    assert "## 5.22.0" in (ROOT / "CHANGELOG.md").read_text()
