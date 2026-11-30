"""VALORANT's own settings on this PC (4.71): sensitivity, crosshair profiles and keybinds, so the aim trainer and the
drills on Nexus play with the same ones without setting them up by hand.

4.90: read from VALORANT's files only, never from the Riot Client or the game: the app opens two files the way any
editor would and doesn't talk to anything of Riot's on this PC.
- %LOCALAPPDATA%\\VALORANT\\Saved\\Config\\<account>\\Windows\\RiotUserSettings.ini (sens, the crosshair profiles, the
  enemy highlight colour and the minimap settings), the account VALORANT last used;
- ...\\WindowsClient\\BackupKeybinds.json (the keys).
(Up to 4.89 the Riot Client's local interface was asked first, while it ran. That interface is Riot's own, not
meant for other programs: tolerated, never approved, so it's not used any more.)

Only what Nexus uses is sent (sensitivities, the crosshair profiles, the keybinds, the enemy highlight colour and the
minimap settings), nothing else of the account: no name, no id, no token. Both settings and keybinds list only what
was changed from VALORANT's defaults; the server fills in the rest (nexus/stats/gamesettings.py)."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

MAX_STRING = 60000                  # the crosshair profiles are a few kB; anything bigger isn't them


def local_appdata() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))


def _short(name: str) -> str:
    """"EAresFloatSettingName::MouseSensitivity" -> "MouseSensitivity"."""
    return str(name).rsplit("::", 1)[-1]


def wanted(kind: str, name: str) -> bool:
    """Only the settings the trainer uses."""
    if kind == "floats":
        return "Sensitivity" in name
    if kind == "strings":
        return name in ("SavedCrosshairProfileData", "CrosshairProfileName")
    return False


EXTRA_WORDS = ("highlightcolor", "enemyhighlight", "minimap")       # 4.90: the enemy colour, the minimap
MAX_EXTRAS = 40


def extra(name: str) -> bool:
    n = name.lower()
    return any(w in n for w in EXTRA_WORDS)


def _bind(m: dict) -> dict | None:
    if not isinstance(m, dict) or not isinstance(m.get("name"), str) or not isinstance(m.get("key"), str):
        return None
    out = {"name": m["name"][:64], "key": m["key"][:64]}
    for k in ("bindIndex", "scale"):
        if isinstance(m.get(k), (int, float)) and not isinstance(m.get(k), bool):
            out[k] = m[k]
    if isinstance(m.get("characterName"), str):
        out["characterName"] = m["characterName"][:64]
    for k in ("shift", "ctrl", "alt", "cmd"):
        if m.get(k) is True:
            out[k] = True
    return out


# ---------------------------------------------------------------------------------------------- VALORANT's files
def config_dir(base: Path | None = None) -> Path:
    return (base or local_appdata()) / "VALORANT" / "Saved" / "Config"


def parse_ini(text: str) -> dict:
    """key=value lines; "EAres…SettingName::" taken off the keys."""
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line[0] in "[;" or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[_short(k.strip())] = v.strip()
    return out


def unquote_ue(v: str) -> str:
    """An Unreal ini string: "{\\"a\\":1}" -> {"a":1}."""
    v = v.strip()
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        v = v[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return v


def account_dir(base: Path | None = None) -> Path | None:
    """The account folder VALORANT used last (RiotLocalMachine.ini's LastKnownUser, else the newest one)."""
    root = config_dir(base)
    try:
        folders = [d for d in root.iterdir() if d.is_dir() and (d / "Windows" / "RiotUserSettings.ini").is_file()]
    except OSError:
        return None
    if not folders:
        return None
    try:
        last = parse_ini((root / "WindowsClient" / "RiotLocalMachine.ini").read_text(encoding="utf-8", errors="replace")).get("LastKnownUser", "")
    except OSError:
        last = ""
    if last:
        for d in folders:
            if d.name.lower().startswith(last.lower()):
                return d
    return max(folders, key=lambda d: (d / "Windows" / "RiotUserSettings.ini").stat().st_mtime)


def from_files(base: Path | None = None) -> dict | None:
    d = account_dir(base)
    if d is None:
        return None
    try:
        ini = parse_ini((d / "Windows" / "RiotUserSettings.ini").read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    out: dict = {"source": "files", "floats": {}, "strings": {}, "actions": [], "axes": [], "extras": {}}
    for k, v in ini.items():
        if extra(k) and len(out["extras"]) < MAX_EXTRAS:
            out["extras"][k[:64]] = unquote_ue(v)[:200]
        if wanted("floats", k):
            try:
                out["floats"][k] = float(v)
            except ValueError:
                pass
        elif wanted("strings", k):
            s = unquote_ue(v)
            if len(s) <= MAX_STRING:
                out["strings"][k] = s
    try:
        kb = json.loads((d / "WindowsClient" / "BackupKeybinds.json").read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        kb = {}
    if isinstance(kb, dict):
        for key, dest in (("actionMappings", "actions"), ("axisMappings", "axes")):
            for m in kb.get(key) or []:
                b = _bind(m)
                if b:
                    out[dest].append(b)
    if not (out["floats"] or out["strings"] or out["actions"] or out["extras"]):
        return None
    return out


def read(base: Path | None = None) -> dict | None:
    return from_files(base)


def digest(d: dict) -> str:
    """The same settings give the same digest (where they came from doesn't count)."""
    core = {k: v for k, v in d.items() if k != "source"}
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:16]
