"""5.23: the first-person view from the game's files: the agent's first-person arms and the game's idle hold the gun
(stats/fprig.py, map3d.js drawFirstPerson()), the gun on the idle's weapon joint by its root joint, seen from the
idle's camera joint.

The game's files can't be in the tests: a tiny first-person skeleton (camera, right hand with its weapon joint, left
hand), an idle where the right hand turns, arms skinned to the hands (plus a helper joint the idle doesn't move) and
guns with sockets are written here in the format FModel exports."""
import gzip
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import _replay  # noqa: E402,F401
from test_game_files import _fmt, _game_app, box, usd_mesh  # noqa: E402
from helpers import add_profile, setup_admin  # noqa: E402,F401

from nexus import gamefiles as gf  # noqa: E402
from nexus.stats import agentmesh as am  # noqa: E402
from nexus.stats import fprig as fp  # noqa: E402

ROOT = Path(__file__).parents[2]
STATIC = ROOT / "nexus" / "web" / "static"
CONTENT = ("Export", "ShooterGame", "Content")

JOINTS = ["Skeleton", "Skeleton/Root", "Skeleton/Root/Camera", "Skeleton/Root/R_Clavicle",
          "Skeleton/Root/R_Clavicle/R_Hand", "Skeleton/Root/R_Clavicle/R_Hand/R_WeaponPoint", "Skeleton/Root/L_Hand"]
# local rest (cm, the files' frame: x ahead, y left, z up): the camera 150 up, the right hand ahead and to the right,
# its weapon joint 2 cm up, the left hand further out
LOCAL = [(0, 0, 0), (0, 0, 0), (0, 0, 150), (0, -15, 130), (25, 5, 0), (0, 0, 2), (50, -5, 133)]
GLOBAL = {"Camera": (0, 0, 150), "R_Clavicle": (0, -15, 130), "R_Hand": (25, -10, 130), "R_WeaponPoint": (25, -10, 132),
          "L_Hand": (50, -5, 133)}
TURN = 10.0                                       # degrees: the right hand turns about z over the idle


def _rows(m):
    return "(" + ", ".join(_fmt(r) for r in m) + ")"


def _tmat(t):
    return _rows([(1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (*t, 1)])


def write_idle(path: Path, name: str = "FP_Rifle_Idle", frames: int = 31, fps: float = 30.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    js = ", ".join(f'"{j}"' for j in JOINTS)

    def rots(k):
        a = math.radians(TURN) * k / (frames - 1) / 2
        q = [(1, 0, 0, 0)] * len(JOINTS)
        q[4] = (math.cos(a), 0, 0, math.sin(a))
        return "[" + ", ".join(_fmt(x) for x in q) + "]"
    tr = "[" + ", ".join(_fmt(t) for t in LOCAL) + "]"
    rot = "\n".join(f"            {k}: {rots(k)}," for k in range(frames))
    path.write_text(
        f'#usda 1.0\n(\n    defaultPrim = "FP_Core_Skeleton"\n    metersPerUnit = 0.01\n    upAxis = "Z"\n'
        f'    timeCodesPerSecond = {fps}\n    startTimeCode = 0\n    endTimeCode = {frames - 1}\n)\n\n'
        f'def SkelRoot "FP_Core_Skeleton" (\n    prepend apiSchemas = ["SkelBindingAPI"]\n)\n{{\n'
        f'    def Skeleton "FP_Core_Skeleton"\n    {{\n        uniform token[] joints = [{js}]\n'
        f'        uniform matrix4d[] restTransforms = [{", ".join(_tmat(t) for t in LOCAL)}]\n    }}\n\n'
        f'    def SkelAnimation "{name}"\n    {{\n        uniform token[] joints = [{js}]\n'
        f'        float3[] translations = {tr}\n        quatf[] rotations.timeSamples = {{\n{rot}\n        }}\n'
        f'        half3[] scales = [{", ".join("(1, 1, 1)" for _ in JOINTS)}]\n    }}\n}}\n')


def write_arms(path: Path, name: str) -> None:
    """A box on each hand; the skeleton also has a helper joint the idle doesn't have."""
    joints = JOINTS + ["Skeleton/Root/R_Clavicle/R_Elbow_Skin_Ndl"]
    glob = [(0, 0, 0), (0, 0, 0), GLOBAL["Camera"], GLOBAL["R_Clavicle"], GLOBAL["R_Hand"], GLOBAL["R_WeaponPoint"],
            GLOBAL["L_Hand"], (10, -15, 125)]
    r, lft = box((20, -14, 126), (30, -6, 134)), box((46, -9, 130), (54, -1, 137))
    pts = r[0] + lft[0]
    faces = r[1] + [tuple(i + 8 for i in f) for f in lft[1]]
    ji = [4] * 8 + [6] * 8
    skel = (f'    uniform token[] joints = [{", ".join(chr(34) + j + chr(34) for j in joints)}]\n'
            f'    uniform matrix4d[] bindTransforms = [{", ".join(_tmat(t) for t in glob)}]\n'
            f'    int[] primvars:skel:jointIndices = [{", ".join(map(str, ji))}] (\n        elementSize = 1\n    )\n'
            f'    float[] primvars:skel:jointWeights = [{", ".join("1" for _ in ji)}] (\n        elementSize = 1\n    )\n'
            f'    color3f[] primvars:displayColor = [{", ".join("(0, 0, 0)" if k < 8 else "(0.5, 1, 0)" for k in range(16))}] (\n'
            f'        interpolation = "vertex"\n    )\n')
    usd_mesh(path, name, pts, faces, extra=skel)


def write_gun(path: Path, name: str) -> None:
    """A gun along +x, the grip at 0, with its sockets (a muzzle and the top of its sights)."""
    pts, faces = box((-30, -3, -10), (80, 3, 15))
    joints = ["Skeleton", "Skeleton/Root", "Skeleton/Root/Muzzle", "Skeleton/Root/Reflex"]
    skel = (f'    uniform token[] joints = [{", ".join(chr(34) + j + chr(34) for j in joints)}]\n'
            f'    uniform matrix4d[] bindTransforms = [{_tmat((0, 0, 0))}, {_tmat((0, 0, 0))}, {_tmat((80, 0, 10))}, '
            f'{_tmat((20, 0, 15))}]\n'
            f'    int[] primvars:skel:jointIndices = [{", ".join("1" for _ in pts)}] (\n        elementSize = 1\n    )\n'
            f'    float[] primvars:skel:jointWeights = [{", ".join("1" for _ in pts)}] (\n        elementSize = 1\n    )\n')
    usd_mesh(path, name, pts, faces, extra=skel)


def write_fp(root: Path, own_idle: bool = False) -> None:
    c = root.joinpath(*CONTENT)
    write_idle(c / "Characters" / "_Core" / "1P" / "Anims" / "FP_Rifle_Idle.usda")
    if own_idle:
        write_idle(c / "Equippables" / "Guns" / "Rifles" / "Carbine" / "1P" / "Anims" / "FP_Carbine_Idle.usda", "FP_Carbine_Idle")
    write_arms(c / "Characters" / "Wushu" / "S0" / "1P" / "Models" / "FP_Wushu_S0_Skelmesh.usda", "FP_Wushu_S0_Skelmesh")
    g = c / "Equippables" / "Guns"
    write_gun(g / "Rifles" / "Carbine" / "S0" / "1P" / "Models" / "GN_Carbine_S0_Skelmesh.usda", "GN_Carbine_S0_Skelmesh")
    write_gun(g / "SMGs" / "MP5" / "S0" / "1P" / "Models" / "GN_MP5_S0_Skelmesh.usda", "GN_MP5_S0_Skelmesh")
    write_gun(g / "Sidearms" / "Revolver" / "S0" / "1P" / "Models" / "GN_Revolver_S0_Skelmesh.usda", "GN_Revolver_S0_Skelmesh")


def _cam(p_cm, cam=GLOBAL["Camera"]):
    """A point in the files' frame (cm) -> the screen's frame (m: x right, y up, -z ahead), camera unturned."""
    x, y, z = (p_cm[i] - cam[i] for i in range(3))
    return np.array([-y, z, -x]) / 100.0


# ------------------------------------------------------------------------------------------------ finding the files
def test_files_found(tmp_path):
    write_fp(tmp_path)
    files = gf.GameFiles(tmp_path)
    assert set(files.fp_models()) == {"Wushu"} and files.fp_models()["Wushu"].name == "FP_Wushu_S0_Skelmesh.usda"
    assert set(files.fp_idles()) == {"fp_rifle_idle"}
    guns = files.gun_models()
    assert fp.idle_for(guns["Carbine"], files.fp_idles()) == "fp_rifle_idle"
    assert fp.idle_for(guns["MP5"], files.fp_idles()) == "fp_rifle_idle"      # long guns: the rifle idle
    assert fp.idle_for(guns["Revolver"], files.fp_idles()) is None              # sidearms keep the old gun
    assert fp.idle_for(guns["Carbine"], {}) is None


def test_a_guns_own_idle_first(tmp_path):
    write_fp(tmp_path, own_idle=True)
    files = gf.GameFiles(tmp_path)
    assert fp.idle_for(files.gun_models()["Carbine"], files.fp_idles()) == "fp_carbine_idle"
    assert fp.idle_for(files.gun_models()["MP5"], files.fp_idles()) == "fp_rifle_idle"


# ------------------------------------------------------------------------------------------------ the maths
def test_camera_frames_put_the_gun_where_the_game_holds_it(tmp_path):
    write_fp(tmp_path)
    files = gf.GameFiles(tmp_path)
    from nexus.stats import agentanim as aa
    cf = fp.camera_frames(aa.read_anim(files.fp_idles()["fp_rifle_idle"]))
    assert cf["frames"] == 16 and abs(cf["fps"] - 15) < 1e-6                     # 31 frames at 30 -> 16 at 15
    names, M = cf["joints"], cf["M"]
    cam = M[:, names.index("Camera")]
    assert np.allclose(cam[:, :3, 3], 0, atol=1e-9)                             # the camera joint is the eye
    w = M[0, names.index(fp.weapon_of(names))]
    assert fp.weapon_of(names) == "R_WeaponPoint"
    assert np.allclose(w[:3, 3], _cam(GLOBAL["R_WeaponPoint"]))                   # 10 cm right, 18 down, 25 ahead
    assert np.allclose(w[:3, 3], [0.10, -0.18, -0.25])
    # the gun (its own frame: metres, y mirrored back, x along the barrel) on the weapon joint by its root joint
    g = am.convert_gun(gf.read_mesh(files.gun_models()["Carbine"]))
    root = np.eye(4)
    root[:3, :3] = np.array(g["root"]).reshape(3, 3).T
    X = w @ np.linalg.inv(root)
    muzzle = X @ np.r_[g["sockets"]["Muzzle"], 1]
    assert np.allclose(muzzle[:3], _cam((25 + 80, -10, 132 + 10)))               # straight ahead of the grip
    left = X @ np.array([0, -0.03, 0, 1.0])                                     # 3 cm to the gun's left
    assert np.allclose(left[:3], _cam((25, -10 + 3, 132)))
    # the last frame: the right hand has turned (and the gun with it), the camera hasn't
    w1 = M[-1, names.index("R_WeaponPoint")]
    d = w1[:3, :3] @ np.array([1.0, 0, 0])                                       # the barrel, in the screen's frame
    assert math.isclose(math.degrees(math.atan2(-d[0], -d[2])), TURN, abs_tol=0.01)   # turned left, like +z in the files


def test_arms_skinned_like_the_browser(tmp_path):
    """map3d.js: a joint's matrix (the idle) · its inverse bind · a vertex of the arms (agentmesh.convert())."""
    write_fp(tmp_path)
    files = gf.GameFiles(tmp_path)
    from nexus.stats import agentanim as aa
    cf = fp.camera_frames(aa.read_anim(files.fp_idles()["fp_rifle_idle"]))
    arms = am.convert(gf.read_mesh(files.fp_models()["Wushu"]))
    ji = {n: i for i, n in enumerate(cf["joints"])}
    names, G = fp.globals_of(aa.read_anim(files.fp_idles()["fp_rifle_idle"]))
    for f in (0, cf["frames"] - 1):
        src = 0 if f == 0 else len(G) - 1                                           # the last frame is the clip's last
        for v, j in zip(arms["V"], arms["J"][:, 0]):
            n = arms["joints"][j]
            p = cf["M"][f, ji[n]] @ np.linalg.inv(arms["bind"][j]) @ np.r_[v, 1]
            raw = v * np.array([1, -1, 1]) * 100                                   # the vertex in the files' frame
            hand = G[src, names.index(n)] @ np.linalg.inv(_rest(n)) @ np.r_[raw, 1]
            assert np.allclose(p[:3], _cam(hand[:3]), atol=2e-3), (f, n)
    assert "R_Elbow_Skin_Ndl" in arms["joints"] and "R_Elbow_Skin_Ndl" not in ji   # map3d.js: from its bind pose


def _rest(name):
    m = np.eye(4)
    m[:3, 3] = GLOBAL[name]
    return m


# ------------------------------------------------------------------------------------------------ building
def test_build_pack_and_sockets(tmp_path):
    write_fp(tmp_path)
    files = gf.GameFiles(tmp_path)
    dest = fp.fp_dir(tmp_path / "out")
    idx = fp.build(files, dest, log=lambda *_: None)
    assert idx["version"] == fp.VERSION and set(idx["idles"]) == {"fp_rifle_idle"}
    assert idx["guns"] == {"Carbine": "fp_rifle_idle", "MP5": "fp_rifle_idle"} and set(idx["arms"]) == {"Wushu"}
    blob = gzip.decompress((dest / "idle_fp_rifle_idle.bin.gz").read_bytes())
    assert blob[:4] == b"NXF1"
    back = fp.read_idle(blob)
    assert back["weapon"] == "R_WeaponPoint" and back["camera"] == "Camera" and back["frames"] == 16
    assert np.allclose(back["M"][0, back["joints"].index("R_WeaponPoint"), :3, 3], [0.10, -0.18, -0.25], atol=1e-6)
    arms = gzip.decompress((dest / "arms_wushu.bin.gz").read_bytes())
    head = json.loads(arms[8:8 + int.from_bytes(arms[4:8], "little")])
    assert arms[:4] == b"NXA1" and "R_Hand" in head["joints"] and head["sections"]["bind"][1] == 64 * len(head["joints"])
    # 5.23.2: the arms keep their vertex colours (green: the glove mask), the third-person agents don't need them
    o, ln = head["sections"]["col"]
    col = np.frombuffer(arms, np.uint8, ln, 8 + int.from_bytes(arms[4:8], "little") + o).reshape(-1, 4)
    pos = np.frombuffer(arms, "<i2", head["nv"] * 3, 8 + int.from_bytes(arms[4:8], "little") + head["sections"]["pos"][0]).reshape(-1, 3)
    right = pos[:, 0] < 400                                                     # mm: the right hand's box (x < 40 cm)
    assert len(col) == head["nv"] and (col[right, 1] == 0).all() and (col[~right, 1] == 255).all() and (col[:, 3] == 255).all()
    assert (col[~right, 0] == 128).all() and fp.VERSION == 2
    assert "C" not in am.convert(gf.read_mesh(files.fp_models()["Wushu"]))
    again = fp.build(files, dest, log=lambda *_: (_ for _ in ()).throw(AssertionError("built again")))
    assert again["arms"] == idx["arms"] and again["idles"] == idx["idles"]           # nothing changed: nothing built
    # 5.23: guns keep their sockets and root joint (GUN_VERSION 3: they're built again once)
    g = am.convert_gun(gf.read_mesh(files.gun_models()["Carbine"]))
    assert am.GUN_VERSION == 3 and g["sockets"]["Muzzle"] == [0.8, 0.0, 0.1] and g["sockets"]["Reflex"] == [0.2, 0.0, 0.15]
    h = json.loads(am.pack(g)[8:8 + int.from_bytes(am.pack(g)[4:8], "little")])
    assert h["sockets"]["Reflex"] == [0.2, 0.0, 0.15] and len(h["root"]) == 9


def test_nothing_without_files(tmp_path):
    assert fp.build(gf.GameFiles(tmp_path), fp.fp_dir(tmp_path / "out")) == {}
    assert not (tmp_path / "out").exists()


# ------------------------------------------------------------------------------------------------ the server
def test_routes_boot_and_drill_page(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    b = _game_app(app, synthetic)
    root = Path(app.extensions["nexus"]["store"].data_dir) / "game"
    write_fp(root)
    b.files = None
    b.build_all()
    c = setup_admin(app)
    pid = add_profile(c)
    idx = b.fp_index()
    r = c.get("/api/fp3d/idle/fp_rifle_idle?h=" + idx["idles"]["fp_rifle_idle"]["hash"])
    assert r.status_code == 200 and r.headers["Content-Encoding"] == "gzip" and "immutable" in r.headers["Cache-Control"]
    assert gzip.decompress(r.data)[:4] == b"NXF1"
    r = c.get("/api/fp3d/arms/wushu")
    assert r.status_code == 200 and gzip.decompress(r.data)[:4] == b"NXA1"
    for bad in ("/api/fp3d/idle/nope", "/api/fp3d/arms/Nobody", "/api/fp3d/arms/a.b"):
        assert c.get(bad).status_code == 404
    assert c.get("/api/game/status").get_json()["first_person"] == 1
    boot = app.extensions["nexus"]["motion_boot"]()
    assert boot["fp"]["idles"] == {"Phantom": "/api/fp3d/idle/fp_rifle_idle?h=" + idx["idles"]["fp_rifle_idle"]["hash"],
                                   "Spectre": "/api/fp3d/idle/fp_rifle_idle?h=" + idx["idles"]["fp_rifle_idle"]["hash"]}
    assert boot["fp"]["arms"] == {"Jett": "/api/fp3d/arms/Wushu?h=" + idx["arms"]["Wushu"]["hash"]}
    assert "Sheriff" in boot["guns"] and "Sheriff" not in boot["fp"]["idles"]       # a sidearm: the old gun
    view = c.get(f"/profiles/{pid}/aim/walk/Testmap").data.decode()
    d = json.loads(view.split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])
    assert d["fp"] == boot["fp"]
    rows = list(app.extensions["nexus"]["stats"].games(pid).rows())
    most = Counter(r.get("agent") for r in rows if r.get("agent")).most_common(1)
    assert d["my_agent"] == (most[0][0] if most else "")
    assert 'id="dr-o-arms"' in view and "dr-o-vmfov" not in view and "Gun field of view" not in view   # like the game: none
    src = (ROOT / "nexus/web/drills.py").read_text()
    assert src.count('"my_agent": my_agent(pid),') == 5                                 # every drill page


def test_scripts():
    m3 = (STATIC / "map3d.js").read_text()
    for x in ("if (vm.fp && drawFirstPerson(vm, asp)) return;", "function idleOf(url)", "function idleMat(I, j, f0, f1, k, out, oo)",
              "function fpArms(m, I)", "function gunFrame(g)", "function sightOf(g)", "mulAt(fpX, 0, fpA, 0, gunFrame(g), 0);",
              "if (aj[j] >= 0) { idleMat(I, aj[j], f0, f1, k, fpA, 0); mulAt(W, j * 16, fpE, 0, fpA, 0); }",
              "else if (par[j] >= 0) mulAt(W, j * 16, W, par[j] * 16, local, j * 16);",
              "fpGun.P[i * 3] = hand * (X[0] * x + X[4] * y + X[8] * z + X[12]);"):
        assert x in m3, x
    js = (STATIC / "drill.js").read_text()
    for x in ("const FP = C.fp || {idles: {}, arms: {}};", "const idle = (FP.idles || {})[gun.name];",
              "fp, groups: GF.posed(", "function armsUrl()", "[opt.arms, MODE === 'death' && D ? D.agent : '', AGENT, C.my_agent, 'Jett']",
              "delete opt.vmfov;", "return {fov: vfovNow(), aspect:", "'myxh', 'solid', 'arms']", "if ($('dr-o-arms')) opt.arms = $('dr-o-arms').value || '';"):
        assert x in js, x


def test_two_tone_arms_and_light():
    """5.23.2: no textures yet, so the arms in two tones from their glove mask, the gun with a light and a highlight."""
    m3 = (STATIC / "map3d.js").read_text()
    for x in ("attribute vec4 vc;", "vec3 c = two > 0.5 ? mix(col, col2, vvc.g) : col;",
              "vec3 L = dot(ld, ld) > 0.0 ? normalize(ld) : normalize(vec3(0.3, 1.0, 0.2));",
              "gl.bindAttribLocation(aprog, 0, 'p');", "if (head.sections.col && head.sections.col[1] === nv * 4) m.cb =",
              "gl.vertexAttribPointer(aloc.vc, 4, gl.UNSIGNED_BYTE, true, 4, 0);",
              "gl.uniform3f(aloc.ld, 0, 0, 0); gl.uniform1f(aloc.spec, 0);", "gl.uniform1f(aloc.two, 0);"):
        assert x in m3, x


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Arms", "The agent you play"):
        assert k in de and "ß" not in de[k]
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 23, 0)
    assert "## 5.23.1" in (ROOT / "CHANGELOG.md").read_text() and "## 5.23.2" in (ROOT / "CHANGELOG.md").read_text()
