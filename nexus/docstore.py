"""5.12: the JSON documents Nexus keeps (practice, quizzes, badges, scrims, premier and review-evening files…) live in
the database (table `docs`, keyed by their path in the data folder) instead of loose files.

    read(path, default)   the document, or default
    write(path, data)     save it (one statement; no file locks, no half-written files)
    exists(path) / delete(path) / delete_under(folder) / under(folder)

A path is stored in the database when it's inside a data folder (a folder with nexus.db above it); anything else is
read and written as a plain file, as before (the CLI, tests without a data folder).

Which documents: the per-player and per-team practice and motivation files (MANAGED below). Folders the app lists
file by file (scouting, review evenings) and the match cache stay files: they're read by listing the folder.

Moving over happens by itself: the first read of a document that's still a file imports it and renames the file to
`<name>.moved` (kept as a copy; the nightly backup has the database). Big match caches (games.json, the match
cache, reports) stay files: they're rebuilt from the match data and read by size and time."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

DB_NAME = "nexus.db"
MOVED = ".moved"
MANAGED = {"trainer.json", "aim.json", "sound.json", "callouts.json", "badges.json", "role_quiz.json",
           "agent_quiz.json", "aimboard.json", "sandbox.json", "card.json", "tryouts.json",
           "myspots.json",                         # 5.20: your own spots (stats/myspots.py)
           "spotcodes.json"}                       # 5.25: spots shared by code (data/aim/spotcodes.json)
MANAGED_DIRS = {"aim", "sandbox"}                 # data/aim/user-<uid>.json, data/sandbox/user-<uid>.json
_local = threading.local()
_roots: dict[Path, Path | None] = {}            # folder -> the data folder above it (or None)
_roots_lock = threading.Lock()


def managed(path: Path) -> bool:
    p = Path(path)
    return p.name in MANAGED or (p.parent.name in MANAGED_DIRS and p.name.startswith("user-") and p.suffix == ".json")


def _root(path: Path) -> Path | None:
    if not managed(path):
        return None
    folder = Path(path).resolve().parent
    with _roots_lock:
        if folder in _roots:
            return _roots[folder]
    found = next((p for p in (folder, *folder.parents) if (p / DB_NAME).is_file()), None)
    with _roots_lock:
        if len(_roots) > 5000:
            _roots.clear()
        _roots[folder] = found
    return found


def _data_root(folder: Path) -> Path | None:
    folder = Path(folder).resolve()
    return next((p for p in (folder, *folder.parents) if (p / DB_NAME).is_file()), None)


def _conn(root: Path) -> sqlite3.Connection:
    conns = getattr(_local, "conns", None)
    if conns is None:
        conns = _local.conns = {}
    c = conns.get(root)
    if c is None:
        c = sqlite3.connect(root / DB_NAME, timeout=30, isolation_level=None)
        c.execute("PRAGMA synchronous = NORMAL")
        c.execute("CREATE TABLE IF NOT EXISTS docs (key TEXT PRIMARY KEY, body TEXT NOT NULL, updated TEXT NOT NULL)")
        conns[root] = c
    return c


def _key(root: Path, path: Path) -> str:
    return Path(path).resolve().relative_to(root.resolve()).as_posix()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _put(c: sqlite3.Connection, key: str, data) -> None:
    c.execute("INSERT INTO docs(key, body, updated) VALUES(?, ?, ?) ON CONFLICT(key) DO UPDATE SET "
              "body = excluded.body, updated = excluded.updated", (key, json.dumps(data, ensure_ascii=False), _now()))


def read(path: Path, default=None):
    path = Path(path)
    root = _root(path)
    if root is None:
        try:
            return json.loads(path.read_text())
        except (OSError, ValueError):
            return default
    c = _conn(root)
    key = _key(root, path)
    row = c.execute("SELECT body FROM docs WHERE key = ?", (key,)).fetchone()
    if row is not None:
        try:
            return json.loads(row[0])
        except ValueError:
            return default
    if path.is_file():                                  # still a file: move it over (once)
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            return default
        _put(c, key, data)
        try:
            path.replace(path.with_name(path.name + MOVED))
        except OSError:
            pass
        return data
    return default


def write(path: Path, data) -> None:
    path = Path(path)
    root = _root(path)
    if root is None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False))
        tmp.replace(path)
        return
    _put(_conn(root), _key(root, path), data)
    if path.is_file():                                  # an old file next to it would come back on a fresh install
        try:
            path.replace(path.with_name(path.name + MOVED))
        except OSError:
            pass


def exists(path: Path) -> bool:
    path = Path(path)
    root = _root(path)
    if root is not None and _conn(root).execute("SELECT 1 FROM docs WHERE key = ?", (_key(root, path),)).fetchone():
        return True
    return path.is_file()


def delete(path: Path) -> None:
    path = Path(path)
    root = _root(path)
    if root is not None:
        _conn(root).execute("DELETE FROM docs WHERE key = ?", (_key(root, path),))
    path.unlink(missing_ok=True)


def delete_under(folder: Path) -> int:
    """Forget every document inside `folder` (a player or a team that's deleted)."""
    folder = Path(folder)
    root = _data_root(folder)
    if root is None:
        return 0
    prefix = _key(root, folder / "x")[:-1]
    cur = _conn(root).execute("DELETE FROM docs WHERE key LIKE ? ESCAPE '\\'",
                              (prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%",))
    return cur.rowcount or 0


def under(folder: Path) -> list[tuple[str, object]]:
    """(path inside `folder`, document) for every document in it (exports)."""
    folder = Path(folder)
    root = _data_root(folder)
    if root is None:
        return []
    prefix = _key(root, folder / "x")[:-1]
    out = []
    for key, body in _conn(root).execute("SELECT key, body FROM docs WHERE substr(key, 1, ?) = ? ORDER BY key",
                                         (len(prefix), prefix)):
        try:
            out.append((key[len(prefix):], json.loads(body)))
        except ValueError:
            continue
    return out
