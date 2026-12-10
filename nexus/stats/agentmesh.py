"""Agent models from the game's files (4.48) for the 3D replay viewer: the third-person model of every agent,
simplified to a few thousand triangles and drawn in one colour (the team's).

The skeleton and the skin weights are kept in the file, so animations can be added later without converting the
models again; without animations the models stand in the pose they're exported in.

4.50: the guns (the default skin of each, guns/<code>.bin.gz, the same format without a skeleton); the animations
are in agentanim.py.

The model's own frame after reading: metres, x forward, y to the right, z up, the feet at 0 (the game's frame; the
exported files have y mirrored, see gamefiles.py). Stored per agent codename (Wushu = Jett, …) in
data/agents3d/<code>.bin.gz with an index (index.json)."""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import struct
import time
from pathlib import Path

import numpy as np

from .. import gamefiles as gf
from .mapmesh import simplify
from .. import atomic

VERSION = 2                   # 2 (5.22.1): finer (20,000 triangles, welded at 2 mm, not 2 cm), the normals outward
TARGET_TRIS = 20000
AGENT_WELD = 0.002                # m: points closer than this are one (the old 2 cm melted faces and fingers)
GUN_VERSION = 3                # 2 (5.22.1): every triangle (the gun in your hand is close up), the magazine on;
                               # 3 (5.23): its sockets (the sight, the muzzle, the left hand) and its root joint
GUN_TRIS = 12000

SOCKETS = ("Reflex", "Muzzle", "Barrel", "Left_Hand_Target", "Magazine_Main")   # 5.23: kept with a gun

# the weapon's name (match data) -> its folder in Equippables/Guns (the game's codename)
WEAPONS = {
    "Classic": "BasePistol", "Shorty": "Slim", "Frenzy": "AutoPistol", "Ghost": "Luger", "Sheriff": "Revolver",
    "Bandit": "Compact", "Stinger": "Vector", "Spectre": "MP5", "Bucky": "PumpShotgun", "Judge": "AutoShotgun",
    "Bulldog": "Burst", "Guardian": "DMR", "Phantom": "Carbine", "Vandal": "AK", "Warden": "BattleRifle",
    "Marshal": "Boltsniper", "Outlaw": "Doublesniper", "Operator": "Leversniper", "Ares": "LMG", "Odin": "HMG",
}


def convert(mesh: gf.Mesh, colors: bool = False) -> dict:
    """-> {"V": (n, 3) m, "N": normals, "T": triangles, "J": joint indices (n, 4), "W": weights (n, 4),
    "joints": names, "parents": [i], "bind": (j, 4, 4)} in the model's own frame (y mirrored back).
    5.23.2: `colors`: also "C" (n, 3), the file's per-vertex colours (the first-person arms: which parts are gloves)."""
    F = np.diag([1.0, -1.0, 1.0])
    P = mesh.points @ F / 100.0
    V, T = simplify(P, mesh.tris[:, ::-1], TARGET_TRIS, AGENT_WELD)   # mirrored: the triangles turned, so they face out
    out = {"V": V, "T": T}
    if mesh.jidx is not None and mesh.jw is not None and len(mesh.joints):
        from scipy.spatial import cKDTree
        _d, near = cKDTree(P).query(V)
        if colors and mesh.colors is not None:
            out["C"] = np.clip(mesh.colors[near], 0, 1)
        J, W = mesh.jidx[near], mesh.jw[near]
        k = J.shape[1]
        if k < 4:
            J = np.pad(J, ((0, 0), (0, 4 - k)))
            W = np.pad(W, ((0, 0), (0, 4 - k)))
        elif k > 4:
            o = np.argsort(-W, axis=1)[:, :4]
            J, W = np.take_along_axis(J, o, 1), np.take_along_axis(W, o, 1)
        s = W.sum(1, keepdims=True)
        W = np.where(s > 0, W / np.where(s > 0, s, 1), np.array([1.0, 0, 0, 0]))
        out["J"], out["W"] = J.astype(np.uint8), W
        names = mesh.joints
        idx = {n: i for i, n in enumerate(names)}
        out["joints"] = [n.rsplit("/", 1)[-1] for n in names]
        out["parents"] = [idx.get(n.rsplit("/", 1)[0], -1) if "/" in n else -1 for n in names]
        if mesh.bind is not None:
            F4 = np.diag([1.0, -1.0, 1.0, 1.0])
            B = np.einsum("ij,njk,kl->nil", F4, mesh.bind, F4)
            B[:, :3, 3] /= 100.0
            out["bind"] = B
    out["N"] = normals(V, T)
    return out


def normals(V, T):
    N = np.zeros_like(V)
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for k in range(3):
        np.add.at(N, T[:, k], fn)
    n = np.linalg.norm(N, axis=1, keepdims=True)
    return N / np.where(n > 0, n, 1)


def pack(m: dict) -> bytes:
    """b"NXA1", u32 header length, header JSON, sections (4-byte aligned): pos i16 x 3 (mm), nrm i8 x 3 (+pad),
    joint u8 x 4, weight u8 x 4, idx u16 or u32 x 3, bind f32 x 16 per joint (column-major); 5.23.2: col u8 x 4
    (r, g, b, 255) when the model keeps its per-vertex colours."""
    V, T = m["V"], m["T"]
    nv = len(V)
    pos = np.round(V * 1000).clip(-32767, 32767).astype("<i2")
    nrm = np.zeros((nv, 4), np.int8)
    nrm[:, :3] = np.round(m["N"] * 127).clip(-127, 127)
    J = m.get("J", np.zeros((nv, 4), np.uint8))
    W = np.round(m.get("W", np.tile([1.0, 0, 0, 0], (nv, 1))) * 255).clip(0, 255).astype(np.uint8)
    big = nv > 65535
    idx = T.astype("<u4" if big else "<u2")
    bind = m.get("bind")
    secs = [("pos", pos.tobytes()), ("nrm", nrm.tobytes()), ("joint", J.astype(np.uint8).tobytes()),
            ("weight", W.tobytes()), ("idx", idx.tobytes()),
            ("bind", np.ascontiguousarray(bind.transpose(0, 2, 1)).astype("<f4").tobytes() if bind is not None else b"")]
    if m.get("C") is not None:
        col = np.full((nv, 4), 255, np.uint8)
        col[:, :3] = np.round(np.asarray(m["C"]) * 255).clip(0, 255)
        secs.append(("col", col.tobytes()))
    head = {"nv": nv, "nt": int(len(T)), "u32": big, "joints": m.get("joints", []), "parents": m.get("parents", []),
            "height": round(float(V[:, 2].max()), 3), "sections": {}}
    if m.get("sockets"):                                          # 5.23: a gun's sockets and root joint
        head["sockets"] = m["sockets"]
    if m.get("root") is not None:
        head["root"] = m["root"]
    body = io.BytesIO()
    for name, data in secs:
        head["sections"][name] = [body.tell(), len(data)]
        body.write(data)
        body.write(b"\0" * ((-len(data)) % 4))
    hj = json.dumps(head, separators=(",", ":")).encode()
    hj += b" " * ((-len(hj)) % 4)
    return b"NXA1" + struct.pack("<I", len(hj)) + hj + body.getvalue()


def out_dir(data_dir) -> Path:
    return Path(data_dir) / "agents3d"


def build_all(files: gf.GameFiles, dest: Path, log=None, only: set[str] | None = None) -> dict:
    """Converts every agent model that's new or changed. -> the index {code: {"hash", "tris", "height", "src"}}."""
    say = log or (lambda *_: None)
    dest.mkdir(parents=True, exist_ok=True)
    idx = read_index(dest)
    for code, f in sorted(files.agent_models().items()):
        if only and code not in only:
            continue
        sig = f"{VERSION}:{f.name}:{f.stat().st_size}"
        if idx.get(code, {}).get("src") == sig and (dest / f"{code.lower()}.bin.gz").is_file():
            continue
        t0 = time.time()
        mesh = gf.read_mesh(f)
        if mesh is None or not len(mesh.tris):
            say(f"{code}: no model in {f.name}")
            continue
        blob = pack(convert(mesh))
        tmp = dest / f"{code.lower()}.tmp"
        with gzip.open(tmp, "wb", compresslevel=6) as fh:
            fh.write(blob)
        tmp.replace(dest / f"{code.lower()}.bin.gz")
        head = json.loads(blob[8:8 + struct.unpack("<I", blob[4:8])[0]])
        idx[code] = {"hash": hashlib.sha1(blob).hexdigest()[:12], "tris": head["nt"], "height": head["height"],
                     "src": sig}
        say(f"{code}: {head['nt']} triangles, {len(blob) // 1024} KB ({time.time() - t0:.1f} s)")
    atomic.write_json(dest / "index.json", idx, indent=1)
    return idx


def convert_gun(mesh: gf.Mesh, mag: gf.Mesh | None = None) -> dict:
    """A gun: metres, y mirrored back, x along the barrel, z up, the grip at 0 (the game's own origin).
    5.22.1: every triangle (it's right in front of you in the drills; the file's own points keep its hard edges), the
    triangles turned to face out after the mirror, and the magazine (its own file) on the gun's Magazine_Main joint.
    5.23: "sockets" (where its joints sit in that frame: Reflex is the top of the sights, Muzzle, Left_Hand_Target…)
    and "root" (its root joint's rotation, column-major 3 x 3: the first-person rig holds the gun by that joint)."""
    P, T = np.asarray(mesh.points, float), np.asarray(mesh.tris)
    names = [j.rsplit("/", 1)[-1] for j in (mesh.joints or [])]
    sockets, root = {}, None
    if mesh.bind is not None and len(names) == len(mesh.bind):
        F4 = np.diag([1.0, -1.0, 1.0, 1.0])
        for k, n in enumerate(names):
            B = F4 @ np.asarray(mesh.bind[k], float) @ F4
            if k == 0:
                root = [round(float(x), 5) for x in B[:3, :3].T.ravel()]
            elif n in SOCKETS:
                sockets[n] = [round(float(x) / 100.0, 5) for x in B[:3, 3]]
    if mag is not None and len(mag.tris):
        mp = np.asarray(mag.points, float)
        if "Magazine_Main" in names and mesh.bind is not None:
            B = np.asarray(mesh.bind[names.index("Magazine_Main")], float)
            if np.linalg.norm(mp.mean(0) - B[:3, 3]) > 15:        # in the joint's own frame (cm): onto the joint
                mp = mp @ B[:3, :3].T + B[:3, 3]
        T = np.vstack([T, np.asarray(mag.tris) + len(P)])
        P = np.vstack([P, mp])
    P = P * np.array([1.0, -1.0, 1.0]) / 100.0
    T = T[:, ::-1]
    if len(T) > GUN_TRIS:
        P, T = simplify(P, T, GUN_TRIS, 0.0005)
    return {"V": P, "T": T, "N": normals(P, T), "sockets": sockets, "root": root}


def guns_dir(dest: Path) -> Path:
    return Path(dest) / "guns"


def build_guns(files: gf.GameFiles, dest: Path, log=None) -> dict:
    """Converts every gun's default model that's new or changed into <dest>/guns. -> the index
    {code: {"hash", "tris", "src"}}."""
    say = log or (lambda *_: None)
    out = guns_dir(dest)
    idx = read_index(out)
    found = files.gun_models()
    if not found:
        return idx
    out.mkdir(parents=True, exist_ok=True)
    for code, f in sorted(found.items()):
        magf = f.parent / f"GN_{code}_Magazine_S0_Staticmesh.usda"          # 5.22.1: its magazine, in the same folder
        sig = f"{GUN_VERSION}:{f.name}:{f.stat().st_size}" + (f":{magf.stat().st_size}" if magf.is_file() else "")
        if idx.get(code, {}).get("src") == sig and (out / f"{code.lower()}.bin.gz").is_file():
            continue
        mesh = gf.read_mesh(f)
        if mesh is None or not len(mesh.tris):
            say(f"gun {code}: no model in {f.name}")
            continue
        blob = pack(convert_gun(mesh, gf.read_mesh(magf) if magf.is_file() else None))
        tmp = out / f"{code.lower()}.tmp"
        with gzip.open(tmp, "wb", compresslevel=6) as fh:
            fh.write(blob)
        tmp.replace(out / f"{code.lower()}.bin.gz")
        head = json.loads(blob[8:8 + struct.unpack("<I", blob[4:8])[0]])
        idx[code] = {"hash": hashlib.sha1(blob).hexdigest()[:12], "tris": head["nt"], "src": sig}
        say(f"gun {code}: {head['nt']} triangles")
    atomic.write_json(out / "index.json", idx, indent=1)
    return idx


def read_index(dest: Path) -> dict:
    try:
        return json.loads((Path(dest) / "index.json").read_text())
    except (OSError, ValueError):
        return {}
