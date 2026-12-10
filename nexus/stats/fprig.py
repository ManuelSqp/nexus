"""The first-person view from the game's files (5.23): every agent's first-person arms (FP_<code>_S0_Skelmesh in
Characters/<code>/S0/1P/Models) and the game's first-person idles (FP_Rifle_Idle, …), so the drills hold the gun
exactly the way the game does: the arms and the gun where the game's own animation puts them, seen from the
animation's camera joint, with its breathing sway.

An idle is stored as camera-relative joint matrices (every joint of the first-person skeleton, 15 frames a second) in
the camera's frame (metres, x right, y up, z back: the screen looks down -z), made for the models' own frame (y
mirrored back, see agentmesh.py): a joint's matrix · its inverse bind · a vertex of the arms = where that vertex is on
screen. The gun sits on the weapon joint (R_WeaponPoint, in the right hand) by its root joint (agentmesh.py keeps a
gun's root joint as "root" in its file).

Which idle a gun uses: one named after the gun (FP_Carbine_Idle, or its name in the game: FP_Sheriff_Idle), else
after its kind (FP_Rifle_Idle for Guns/Rifles/…; 5.24.1: FP_Pistol_Idle for the sidearms, FP_LMG_Idle for the
heavies, …, see KIND_WORDS), else the rifle idle for every gun but the sidearms (they keep the hand-placed gun).

5.29: every agent's arms are checked against the idles: arms whose skin hangs mostly on joints the idles don't move
(another skeleton) are skipped, so the drill shows Jett's arms instead of broken ones (FIT; "skipped" in the index,
so they aren't read again until their file changes). summary() is what `nexus build-game` prints about it.

Stored in data/agents3d/fp/: arms_<code>.bin.gz (agentmesh.pack()), idle_<name>.bin.gz (pack_idle()) and
index.json {"idles": {name: {hash, frames, src, joints}}, "guns": {gun code: idle name},
"arms": {code: {hash, tris, src, fit}}, "skipped": {code: {src, fit}}, "no_idle": [gun codes held the old way]}."""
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
from . import agentanim as aa
from . import agentmesh as am

VERSION = 3                                 # 2 (5.23.2): the arms keep their per-vertex colours (gloves); 3 (5.29): fit
FIT = 0.5                                   # 5.29: the least share of the arms' skin on joints the idles move (Jett: 0.97)
FPS = 15.0                                  # stored frames a second (the game's idles: 30)
CAMERA = "Camera"
WEAPON = ("R_WeaponPoint", "MasterWeapon")  # the joint the gun sits on (the first one there)
RIFLE = "fp_rifle_idle"
# 5.24.1: other names the game may give a kind's idle (Guns/<kind folder>/…): FP_Pistol_Idle for the sidearms, …
KIND_WORDS = {"sidearm": ("pistol", "sidearm", "handgun"), "pistol": ("pistol",), "smg": ("smg", "submachinegun"),
              "shotgun": ("shotgun",), "sniper": ("sniper",), "heav": ("lmg", "hmg", "heavy", "machinegun"),
              "machine": ("lmg", "hmg", "heavy", "machinegun"), "lmg": ("lmg", "heavy")}
# the camera joint's frame (x ahead, y left, z up, like the files) -> the screen's (x right, y up, z back)
CAM = np.array([[0.0, -1, 0, 0], [0, 0, 1, 0], [-1, 0, 0, 0], [0, 0, 0, 1]])
FLIP = np.diag([1.0, -1.0, 1.0, 1.0])       # the models' y mirrored back (agentmesh.py)


def quat_mats(q: np.ndarray) -> np.ndarray:
    """(…, 4) quaternions (w, x, y, z) -> (…, 3, 3) rotations."""
    q = q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], -1),
                     np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], -1),
                     np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1)], -2)


def globals_of(anim: dict) -> tuple[list[str], np.ndarray]:
    """-> (joint names, (F, J, 4, 4) world matrices in the file's frame, cm). A joint whose parent isn't in the clip
    hangs on its nearest ancestor that is."""
    paths = anim["joints"]
    idx = {p: i for i, p in enumerate(paths)}
    par = []
    for p in paths:
        q, k = p, -1
        while "/" in q and k < 0:
            q = q.rsplit("/", 1)[0]
            k = idx.get(q, -1)
        par.append(k)
    T, R = np.asarray(anim["T"], float), np.asarray(anim["R"], float)
    nf = max(len(T), len(R))
    T = np.broadcast_to(T, (nf, *T.shape[1:])) if len(T) == 1 else T[:nf]
    R = np.broadcast_to(R, (nf, *R.shape[1:])) if len(R) == 1 else R[:nf]
    L = np.zeros((nf, len(paths), 4, 4))
    L[..., :3, :3] = quat_mats(R)
    L[..., :3, 3] = T
    L[..., 3, 3] = 1
    G = np.zeros_like(L)
    for k in range(len(paths)):
        G[:, k] = L[:, k] if par[k] < 0 or par[k] >= k else G[:, par[k]] @ L[:, k]
    return [p.rsplit("/", 1)[-1] for p in paths], G


def camera_frames(anim: dict, fps: float = FPS) -> dict | None:
    """-> {"joints", "fps", "frames", "M": (frames, J, 4, 4) float}: each joint relative to the camera joint, in the
    screen's frame (metres), times the y mirror (for the models' frame), resampled to `fps`. None without a camera."""
    names, G = globals_of(anim)
    if CAMERA not in names:
        return None
    cam = G[:, names.index(CAMERA)]
    M = CAM @ np.linalg.inv(cam)[:, None] @ G @ FLIP
    M[..., :3, 3] /= 100.0
    nf = len(M)
    src = float(anim.get("fps") or 30.0)
    dur = (nf - 1) / src if nf > 1 else 0.0
    n = max(1, int(round(dur * fps)) + 1) if dur > 0 else 1
    if n > 1 and n < nf:
        x = np.linspace(0, nf - 1, n)
        i0 = np.floor(x).astype(int)
        i1 = np.minimum(i0 + 1, nf - 1)
        k = (x - i0)[:, None, None, None]
        M = M[i0] * (1 - k) + M[i1] * k
        out_fps = (n - 1) / dur
    else:
        out_fps = src
    return {"joints": names, "fps": out_fps, "frames": len(M), "M": M}


def weapon_of(names: list[str]) -> str | None:
    return next((w for w in WEAPON if w in names), None)


def pack_idle(cf: dict, name: str) -> bytes:
    """b"NXF1", u32 header length, header JSON {name, fps, frames, joints, weapon, sections}, then "mat": per frame,
    per joint the top three rows of its matrix, column by column (12 f32: x axis, y axis, z axis, position)."""
    M = np.asarray(cf["M"])
    mat = np.ascontiguousarray(M[..., :3, :].transpose(0, 1, 3, 2)).astype("<f4").tobytes()
    head = {"name": name, "fps": round(float(cf["fps"]), 4), "frames": int(cf["frames"]), "joints": cf["joints"],
            "weapon": weapon_of(cf["joints"]), "camera": CAMERA, "sections": {"mat": [0, len(mat)]}}
    hj = json.dumps(head, separators=(",", ":")).encode()
    hj += b" " * ((-len(hj)) % 4)
    return b"NXF1" + struct.pack("<I", len(hj)) + hj + mat


def read_idle(blob: bytes) -> dict:
    n = struct.unpack("<I", blob[4:8])[0]
    head = json.loads(blob[8:8 + n])
    o, ln = head["sections"]["mat"]
    m = np.frombuffer(blob[8 + n + o:8 + n + o + ln], "<f4").reshape(head["frames"], len(head["joints"]), 4, 3)
    M = np.zeros((head["frames"], len(head["joints"]), 4, 4))
    M[..., :3, :] = m.transpose(0, 1, 3, 2)
    M[..., 3, 3] = 1
    return {**head, "M": M}


def fp_dir(agents_dir) -> Path:
    return Path(agents_dir) / "fp"


def read_index(dest: Path) -> dict:
    try:
        return json.loads((Path(dest) / "index.json").read_text())
    except (OSError, ValueError):
        return {}


def idle_for(gun_path: Path, idles: dict[str, Path]) -> str | None:
    """The idle a gun is held in (see the top)."""
    parts = gun_path.parts
    if "Guns" not in parts or parts.index("Guns") + 2 >= len(parts):
        return RIFLE if RIFLE in idles else None
    i = parts.index("Guns")
    kind, code = parts[i + 1].lower(), parts[i + 2].lower()
    names = [n.lower() for n, c in am.WEAPONS.items() if c.lower() == code]          # Revolver -> Sheriff
    words = [w for k, ws in KIND_WORDS.items() if k in kind for w in ws]             # 5.24.1: Sidearms -> pistol, …
    for stem in (f"fp_{code}_idle", *(f"fp_{n}_idle" for n in names), f"fp_{kind}_idle", f"fp_{kind.rstrip('s')}_idle",
                 *(f"fp_{w}_idle" for w in words)):
        if stem in idles:
            return stem
    if "sidearm" in kind or "pistol" in kind or code in {s.lower() for s in aa.SIDEARMS}:
        return None
    return RIFLE if RIFLE in idles else None


def fit_of(mesh, joints: set[str]) -> float:
    """5.29: the share of the arms' skin weight on joints the idles move (the rest follow their parent joint)."""
    if not joints or mesh.jidx is None or mesh.jw is None or not len(mesh.joints):
        return 0.0
    names = [j.rsplit("/", 1)[-1] for j in mesh.joints]
    moved = np.array([n in joints for n in names])
    jidx, jw = np.asarray(mesh.jidx), np.asarray(mesh.jw, float)
    total = float(jw.sum())
    return float((jw * moved[np.clip(jidx, 0, len(names) - 1)]).sum() / total) if total > 0 else 0.0


def summary(idx: dict) -> list[str]:
    """5.29: what `nexus build-game` prints about the first-person view: whose arms, which guns on which idle, what
    the export still lacks."""
    if not idx.get("arms") and not idx.get("idles"):
        return ["first person: no first-person arms or idles in the export (docs/recordings-and-replays.md › First-person view)"]
    out = [f"first person: arms for {len(idx.get('arms', {}))} agents: " + ", ".join(sorted(idx.get("arms", {})))]
    if idx.get("skipped"):
        out.append("first person: arms that don't fit the idles (Jett's are shown instead): "
                   + ", ".join(f"{k} ({v.get('fit', 0):.0%})" for k, v in sorted(idx["skipped"].items())))
    by: dict[str, list[str]] = {}
    for gun, stem in sorted(idx.get("guns", {}).items()):
        by.setdefault(stem, []).append(gun)
    for stem, guns in sorted(by.items()):
        out.append(f"first person: {stem}: " + ", ".join(guns))
    names = {c.lower(): n for n, c in am.WEAPONS.items()}
    if idx.get("no_idle"):
        out.append("first person: no idle in the export for these, so they keep the hand-placed gun: "
                   + ", ".join(sorted(names.get(c.lower(), c) for c in idx["no_idle"])))
    return out


def _idle_joints(dest: Path, stem: str) -> list[str]:
    try:
        with gzip.open(dest / f"idle_{stem}.bin.gz", "rb") as fh:
            blob = fh.read()
        return json.loads(blob[8:8 + struct.unpack("<I", blob[4:8])[0]])["joints"]
    except (OSError, ValueError, KeyError, struct.error):
        return []


def _write(dest: Path, name: str, blob: bytes) -> str:
    tmp = dest / f"{name}.tmp"
    with gzip.open(tmp, "wb", compresslevel=6) as fh:
        fh.write(blob)
    tmp.replace(dest / f"{name}.bin.gz")
    return hashlib.sha1(blob).hexdigest()[:12]


def build(files: gf.GameFiles, dest: Path, log=None) -> dict:
    """Converts the first-person idles the guns use and every agent's first-person arms that are new or changed.
    -> the index."""
    say = log or (lambda *_: None)
    idles = files.fp_idles()
    arms = files.fp_models()
    old = read_index(dest)
    if not idles or not arms:
        return old
    dest.mkdir(parents=True, exist_ok=True)
    idx = {"version": VERSION, "idles": {}, "guns": {}, "arms": {}, "skipped": {}}
    guns = files.gun_models()
    for code, f in sorted(guns.items()):
        stem = idle_for(f, idles)
        if stem:
            idx["guns"][code] = stem
    for stem in sorted(set(idx["guns"].values())):
        f = idles[stem]
        sig = f"{VERSION}:{f.name}:{f.stat().st_size}"
        have = old.get("idles", {}).get(stem, {})
        if have.get("src") == sig and (dest / f"idle_{stem}.bin.gz").is_file():
            idx["idles"][stem] = {**have, "joints": have.get("joints") or _idle_joints(dest, stem)}
            continue
        cf = camera_frames(aa.read_anim(f) or {"joints": []}) if f else None
        if not cf or not weapon_of(cf["joints"]):
            say(f"first person: {f.name} has no camera or weapon joint")
            for k in [k for k, v in idx["guns"].items() if v == stem]:
                del idx["guns"][k]
            continue
        h = _write(dest, f"idle_{stem}", pack_idle(cf, f.stem))
        idx["idles"][stem] = {"hash": h, "frames": cf["frames"], "src": sig, "joints": list(cf["joints"])}
        say(f"first person: {f.stem}, {cf['frames']} frames")
    moved = {j for v in idx["idles"].values() for j in v.get("joints", [])}
    for code, f in sorted(arms.items()):
        sig = f"{VERSION}:{am.VERSION}:{f.name}:{f.stat().st_size}"
        have = old.get("arms", {}).get(code, {})
        if have.get("src") == sig and (dest / f"arms_{code.lower()}.bin.gz").is_file():
            idx["arms"][code] = have
            continue
        gone = old.get("skipped", {}).get(code, {})
        if gone.get("src") == sig:                          # 5.29: didn't fit last time, same file
            idx["skipped"][code] = gone
            continue
        t0 = time.time()
        mesh = gf.read_mesh(f)
        if mesh is None or not len(mesh.tris) or mesh.bind is None:
            say(f"{code}: no first-person arms in {f.name}")
            continue
        fit = fit_of(mesh, moved) if moved else 1.0
        if fit < FIT:
            idx["skipped"][code] = {"src": sig, "fit": round(fit, 3)}
            (dest / f"arms_{code.lower()}.bin.gz").unlink(missing_ok=True)
            say(f"{code}: first-person arms skipped, only {fit:.0%} of them move with the idle (another skeleton)")
            continue
        blob = am.pack(am.convert(mesh, colors=True))
        head = json.loads(blob[8:8 + struct.unpack("<I", blob[4:8])[0]])
        idx["arms"][code] = {"hash": _write(dest, f"arms_{code.lower()}", blob), "tris": head["nt"], "src": sig,
                             "fit": round(fit, 3)}
        say(f"{code}: first-person arms, {head['nt']} triangles, {fit:.0%} on the idle ({time.time() - t0:.1f} s)")
    if not idx["idles"]:
        idx["guns"] = {}
    idx["no_idle"] = sorted(c for c in guns if c not in idx["guns"])    # 5.29: for summary()
    buf = io.StringIO()
    json.dump(idx, buf, indent=1)
    (dest / "index.json").write_text(buf.getvalue())
    return idx
