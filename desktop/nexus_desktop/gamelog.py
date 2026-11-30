"""The matches you played, from VALORANT's own log file on this PC (4.90): custom games too (scrims), which Riot's
match history behind HenrikDev doesn't always list. Only the match IDs and when they were seen are sent; Nexus
loads the match itself from HenrikDev, like any other.

The app only reads the text files VALORANT writes (%LOCALAPPDATA%\\VALORANT\\Saved\\Logs\\ShooterGame.log and the
ShooterGame-backup-*.log of earlier starts), the way any editor would: nothing of the game or the Riot Client is
touched. A log line looks like "[2026.11.30-19.05.12:345][123]LogSomething: ... <text>"; a match ID is a UUID right
after "match" (MatchID, match id, /matches/...). Anything else in the log stays on this PC."""
from __future__ import annotations

import re
from pathlib import Path

from .valsettings import local_appdata

UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
MATCH_RE = re.compile(r"(?i)(?:match[\s_-]*id|matchid|/matches/|match[\s:=\"'(]+)[\s:=\"'(]{0,4}(" + UUID + ")")
STAMP_RE = re.compile(r"^\[(\d{4})\.(\d{2})\.(\d{2})-(\d{2})\.(\d{2})\.(\d{2})")
READ_BYTES = 8 * 1024 * 1024       # the end of each file (a long session writes a lot)
MAX_FILES = 6
MAX_IDS = 40


def logs_dir(base: Path | None = None) -> Path:
    return (base or local_appdata()) / "VALORANT" / "Saved" / "Logs"


def files(base: Path | None = None) -> list[Path]:
    """ShooterGame.log and the backups, newest first."""
    d = logs_dir(base)
    try:
        fs = [f for f in d.iterdir() if f.is_file() and f.name.startswith("ShooterGame") and f.suffix == ".log"]
    except OSError:
        return []
    return sorted(fs, key=lambda f: f.stat().st_mtime, reverse=True)[:MAX_FILES]


def _tail(f: Path) -> str:
    try:
        with f.open("rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - READ_BYTES))
            return fh.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def parse(text: str) -> list[dict]:
    """[{id, at ("2026-11-30T19:05:12", the log's clock) or ""}] in the order first seen."""
    seen: dict[str, str] = {}
    at = ""
    for line in text.splitlines():
        st = STAMP_RE.match(line)
        if st:
            y, mo, d, h, mi, s = st.groups()
            at = f"{y}-{mo}-{d}T{h}:{mi}:{s}"
        for m in MATCH_RE.finditer(line):
            mid = m.group(1).lower()
            if mid not in seen and mid != "00000000-0000-0000-0000-000000000000":
                seen[mid] = at
    return [{"id": k, "at": v} for k, v in seen.items()]


def read(base: Path | None = None) -> list[dict]:
    """The match IDs in VALORANT's logs on this PC, the newest MAX_IDS (oldest first)."""
    out: dict[str, str] = {}
    for f in reversed(files(base)):                  # oldest file first, so newer sightings come last
        for x in parse(_tail(f)):
            out.setdefault(x["id"], x["at"])
    items = [{"id": k, "at": v} for k, v in out.items()]
    items.sort(key=lambda x: x["at"] or "")
    return items[-MAX_IDS:]
