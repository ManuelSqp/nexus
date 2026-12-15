"""The backup replay reader (5.107): ValorantReplayParser (github.com/michel-giehl/ValorantReplayParser, MIT, C#).

vrfkit reads the replay files (.vrf); after a new VALORANT patch it sometimes needs a few days for an update, and
ValorantReplayParser is often first. When vrfkit can't read a file, Nexus tries this one and turns its export
(NDJSON: events + movement) into the same compact data vrfkit's export gives (replayfile.extract):

- the players (from BombPlayerState: Subject), the start of every round (ClientRoundStart), every death with its
  killer (MulticastNotifyKilledEnemy, characters resolved to players through BombPlayerState.SpawnedCharacter and
  the footstep events), the spike (BombPlanted/Defused/ExplodedRPC), the match id (GameState.MatchID) and the map;
- positions of every player, thinned the same way (one per replayfile.SAMPLE_MS, parked characters left out).

Not in it: ability casts and effects (smokes, walls ...), which only vrfkit reads. Such data is marked
"reader": "vrp"; once vrfkit reads the patch, the kept file is read again with vrfkit (upgrade_vrp_reads).

Checked on a full 13.09 ranked match against vrfkit: the same 10 players, round starts within 1 ms, all 161
deaths with the same killer (within 14 ms), the spike within 21 ms, the same 172 493 positions to 0.1 units.

The program is built from source with the .NET SDK (`nexus vrp-install`, also run by the vrfkit update service)
into ~/.local/share/nexus/vrp; its export of a full match is a few GB of text for a moment, so it needs that much
free space in the work folder.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import replayfile as rf

log_ = logging.getLogger(__name__)

REPO = "https://github.com/michel-giehl/ValorantReplayParser"
BRANCH = "main"
EXE = "CliReader"
EXPORT_TIMEOUT_S = 15 * 60
BUILD_TIMEOUT_S = 30 * 60
MIN_FREE_BYTES = 8 * 1024 ** 3          # a full match exports to ~5 GB of NDJSON before it's thinned
SPIKE = {"BombPlantedRPC": "spikePlanted", "BombDefusedRPC": "spikeDefused", "BombExplodedRPC": "spikeExploded"}
FN_RE = re.compile(r'"function_name":"([A-Za-z_]+)"')
MATCH_RE = re.compile(r'"MatchID":"(' + rf.UUID_RE.pattern + ')"')
MAP_RE = re.compile(r"/Game/Maps/([A-Za-z0-9_]+)/")
MOVE_RE = re.compile(r'"time_ms":(\d+),.*?"shooter_character_net_guid":(\d+),.*?'
                     r'"position":\{"x":([-\d.eE]+),"y":([-\d.eE]+),"z":([-\d.eE]+)\},"yaw":([-\d.eE]+)')


class VrpError(rf.ReplayError):
    pass


# ---------------------------------------------------------------------------
# the program
# ---------------------------------------------------------------------------
def home() -> Path:
    return Path(os.environ.get("NEXUS_VRP_HOME") or Path.home() / ".local" / "share" / "nexus" / "vrp")


def vrp_path(setting: str = "") -> str:
    """The setting, else $NEXUS_VRP, else the one `nexus vrp-install` built, else CliReader on the PATH; "" if none."""
    for cand in (setting.strip(), os.environ.get("NEXUS_VRP", "").strip()):
        if cand:
            return cand
    built = home() / "bin" / EXE
    if built.is_file():
        return str(built)
    return shutil.which(EXE) or ""


def available(setting: str = "") -> bool:
    p = vrp_path(setting)
    return bool(p) and Path(p).is_file() and os.access(p, os.X_OK)


def export(exe: str, vrf: Path, out_dir: Path) -> Path:
    """CliReader export <vrf> -o <out_dir>."""
    try:
        r = subprocess.run([exe, "export", str(vrf), "-o", str(out_dir)], capture_output=True, text=True,
                           timeout=EXPORT_TIMEOUT_S)
    except FileNotFoundError:
        raise VrpError(f"ValorantReplayParser was not found ({exe}).")
    except subprocess.TimeoutExpired:
        raise VrpError("ValorantReplayParser took too long to read the replay file.")
    man = out_dir / "manifest.json"
    if r.returncode != 0 or not man.is_file():
        last = next((ln for ln in reversed((r.stderr or r.stdout or "").splitlines()) if ln.strip()), "")
        raise VrpError(f"ValorantReplayParser couldn't read the replay file{': ' + last.strip()[:200] if last else ''}")
    if json.loads(man.read_text()).get("parse_status") != "completed":
        raise VrpError("ValorantReplayParser read the replay file only in part.")
    return out_dir


# ---------------------------------------------------------------------------
# export -> the compact data (the same shape as replayfile.extract)
# ---------------------------------------------------------------------------
def extract(export_dir: Path, vrf_name: str = "") -> dict:
    export_dir = Path(export_dir)
    manifest = json.loads((export_dir / "manifest.json").read_text())
    ps_sub: dict[int, str] = {}                 # BombPlayerState actor -> player (subject)
    char_ps: dict[int, int] = {}                # the agent body spawned for it -> that player state
    char_step: dict[int, str] = {}              # a body -> player, from the footsteps (when the above misses one)
    rounds: list[list[int]] = []
    kills: list[tuple[int, int | None, int | None]] = []
    spike: list[list] = []
    match_id, map_code = "", ""
    with open(export_dir / "events.ndjson", encoding="utf-8") as f:
        for line in f:
            head = line[:48]
            if '"rpc_received"' in head:
                m = FN_RE.search(line, 0, 1200)
                fn = m.group(1) if m else ""
                if fn == "ClientRoundStart":
                    rounds.append([len(rounds), int(json.loads(line)["time_ms"])])
                elif fn == "MulticastNotifyKilledEnemy":
                    d = json.loads(line)
                    p = d.get("payload") or {}
                    kills.append((int(d["time_ms"]), (p.get("KillerCharacter") or {}).get("net_guid"),
                                  (p.get("KilledCharacter") or {}).get("net_guid")))
                elif fn in SPIKE:
                    spike.append([SPIKE[fn], int(json.loads(line)["time_ms"])])
            elif '"export_group_received"' in head:
                if 'BombPlayerState.BombPlayerState_C"' in line:
                    d = json.loads(line)
                    p, ps = d.get("payload") or {}, d.get("actor_net_guid")
                    if p.get("Subject"):
                        ps_sub[ps] = str(p["Subject"]).lower()
                    g = (p.get("SpawnedCharacter") or {}).get("net_guid")
                    if g:
                        char_ps[g] = ps
                elif not match_id and '"MatchID"' in line:
                    m = MATCH_RE.search(line)
                    match_id = m.group(1).lower() if m else ""
            elif '"valorant_footstep_received"' in head:
                d = json.loads(line)
                if d.get("subject") and d.get("character_net_guid"):
                    char_step.setdefault(d["character_net_guid"], str(d["subject"]).lower())
            if not map_code and "/Game/Maps/" in line:
                m = MAP_RE.search(line)
                map_code = m.group(1) if m else ""

    def who(guid) -> str:
        if guid is None:
            return ""
        ps = char_ps.get(guid)
        return ps_sub.get(ps, "") if ps is not None and ps in ps_sub else char_step.get(guid, "")

    deaths = sorted([t, who(a), who(b)] for t, a, b in kills)
    pos: dict[str, list] = {}
    last: dict[str, int] = {}
    with open(export_dir / "movement.ndjson", encoding="utf-8") as f:
        for line in f:
            m = MOVE_RE.search(line, 0, 800)
            if not m:
                continue
            sub = who(int(m.group(2)))
            if not sub:
                continue                                   # ability pawns, drones, cameras
            t = int(m.group(1))
            x, y, z, yaw = (float(m.group(i)) for i in (3, 4, 5, 6))
            if (x == 0 and y == 0 and z == 0) or abs(x) > rf.PARKED or abs(y) > rf.PARKED or z < -rf.PARKED:
                continue
            b = t // rf.SAMPLE_MS
            if last.get(sub) == b:
                continue
            last[sub] = b
            pos.setdefault(sub, []).append([t, round(x, 1), round(y, 1), round(z, 1), round(yaw, 1)])
    for v in pos.values():
        v.sort(key=lambda p: p[0])
    players = {s: {"agent_id": ""} for s in sorted(set(ps_sub.values()))}
    return {
        "format": rf.FORMAT, "reader": "vrp", "casts": [], "effects": [],
        "match_id": match_id or rf._match_id({}, vrf_name),
        "build": str(manifest.get("replay_build") or ""),
        "duration_ms": int(manifest.get("duration_ms") or 0),
        "map_url": f"/Game/Maps/{map_code}/{map_code}" if map_code else "",
        "players": players, "rounds": rounds, "deaths": deaths,
        "spike": sorted(spike, key=lambda s: s[1]), "pos": pos,
    }


def read(vrf: Path, work_dir: Path, setting: str = "") -> dict:
    """The backup read of one .vrf -> the compact data. Raises VrpError when it isn't installed or can't."""
    exe = vrp_path(setting)
    if not exe or not available(setting):
        raise VrpError("ValorantReplayParser isn't installed (nexus vrp-install).")
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(work_dir).free < MIN_FREE_BYTES:
        raise VrpError("Not enough free space for ValorantReplayParser's export (8 GB).")
    out = Path(tempfile.mkdtemp(prefix="vrp-", dir=work_dir))
    try:
        shutil.rmtree(out)                                 # the program creates the folder itself
        export(exe, Path(vrf), out)
        return extract(out, Path(vrf).name)
    finally:
        shutil.rmtree(out, ignore_errors=True)


# ---------------------------------------------------------------------------
# `nexus vrp-install`: build (or update) it from source
# ---------------------------------------------------------------------------
def _run(cmd: list[str], timeout: int = 300, **kw) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, **kw)
    except subprocess.TimeoutExpired:
        raise VrpError(f"{Path(cmd[0]).name} took too long")
    except FileNotFoundError:
        raise VrpError(f"{cmd[0]} isn't installed")


def latest_commit(repo: str = REPO, branch: str = BRANCH) -> str:
    r = _run(["git", "ls-remote", repo, f"refs/heads/{branch}"], timeout=60)
    if r.returncode != 0 or not r.stdout.split():
        raise VrpError(f"couldn't ask GitHub for ValorantReplayParser's newest version: {r.stderr.strip()[:200]}")
    return r.stdout.split()[0]


def installed_commit() -> str:
    try:
        return (home() / "commit").read_text().strip()
    except OSError:
        return ""


def install(force: bool = False, say=lambda m: None) -> str:
    """Build the newest ValorantReplayParser into home()/bin (only when GitHub has a newer commit, or force).
    Needs git and the .NET 10 SDK (`dotnet`). -> what happened."""
    dotnet = shutil.which("dotnet")
    if not dotnet:
        raise VrpError("The .NET SDK isn't installed (sudo apt install dotnet-sdk-10.0).")
    sha = latest_commit()
    if not force and installed_commit() == sha and (home() / "bin" / EXE).is_file():
        return f"up to date ({sha[:7]})"
    home().mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home()) as tmp:
        src, out = Path(tmp) / "src", Path(tmp) / "bin"
        say(f"loading ValorantReplayParser {sha[:7]} …")
        for cmd in (["git", "clone", "-q", REPO, str(src)], ["git", "-C", str(src), "checkout", "-q", sha]):
            r = _run(cmd, timeout=600)
            if r.returncode != 0:
                raise VrpError(f"{cmd[1]}: {r.stderr.strip()[:300]}")
        (src / "global.json").unlink(missing_ok=True)      # pins an exact SDK; any .NET 10 SDK builds it
        say("building (a few minutes) …")
        r = _run([dotnet, "publish", str(src / "src" / "CliReader" / "CliReader.csproj"), "-c", "Release",
                  "-o", str(out), "--nologo"], timeout=BUILD_TIMEOUT_S)
        if r.returncode != 0 or not (out / EXE).is_file():
            last = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()][-3:]
            raise VrpError("build failed: " + " · ".join(last)[:400])
        check = _run([str(out / EXE), "--version"], timeout=60)
        if check.returncode != 0:
            raise VrpError("the new build doesn't start")
        dest = home() / "bin"
        old = home() / "bin.prev"
        shutil.rmtree(old, ignore_errors=True)
        if dest.exists():
            dest.rename(old)
        shutil.move(str(out), dest)
    (home() / "commit").write_text(sha + "\n")
    return f"installed {sha[:7]}"
