"""Nightly backups of everything people typed into Nexus (Settings › Backups).

One .tar.gz per night with the database (a consistent copy made with SQLite's backup API, safe
while Nexus runs), players, teams, notes, strats and reports. Left out because they can be
rebuilt or are huge: the match cache, uploaded VODs, clips, raw replay files and unfinished uploads. The newest
`keep` backups stay; older ones are deleted. Point the folder at your NAS so a dead disk can't
take the backups with it.

Restore: stop Nexus, unpack the archive into the data folder (it contains nexus.db,
profiles/, teams/, reports/ ...), start Nexus again.

5.2: every nightly backup is tested right after (verify): the whole archive is read back and its database checked
by SQLite, so a backup that couldn't be restored is noticed the next morning, not on the day it's needed."""
from __future__ import annotations

import errno
import json
import os
import sqlite3
import tarfile
import tempfile
import time
from datetime import datetime
from pathlib import Path

SKIP_DIRS = {"cache", "backups", "tmp", "uploads", "clips", "__pycache__",
             # 5.109: what can be made again: the game's own exported files (export them again from the game; they
             # also must never leave the server, e.g. in an off-site copy) and the 3D maps built from them
             "game", "maps3d"}
LEVEL = 1          # 5.109: gzip level; most of what's packed is compressed already (.json.gz, images): 9 was slow
# .vrf: the game's replay files (4.9) are big; their compact data (replays/*.json.gz) is backed up and is all reports use
SKIP_SUFFIX = {".mp4", ".mkv", ".mov", ".webm", ".part", ".tmp", ".vrf"}
PREFIX = "nexus-backup-"
OLD_PREFIX = "valcoach-backup-"           # archives made before 4.5 still count for the list and the retention


def backup_dir(store) -> Path:
    d = (store.get("backup_dir") or "").strip()
    folder = clean_folder(d, store.data_dir)[0] if d else None
    return folder or store.data_dir / "backups"


def _keep(store) -> int:
    try:
        return max(1, min(365, int(store.get("backup_keep") or 14)))
    except ValueError:
        return 14


def explain(e: BaseException, folder: Path | str) -> str:
    """A failed write in words: a read-only folder is almost always the service's sandbox, not the disk."""
    if isinstance(e, OSError) and e.errno in (errno.EROFS, errno.EACCES, errno.EPERM):
        why = "is read-only for Nexus" if e.errno == errno.EROFS else "isn't writable for the user Nexus runs as"
        return (f"The backup folder {folder} {why}. If Nexus runs as a systemd service, it may only write to its data "
                f"folder: add the line ReadWritePaths={folder} to the [Service] part of nexus.service, then "
                "sudo systemctl daemon-reload and sudo systemctl restart nexus. Otherwise check the folder's owner "
                "(sudo chown) or leave the folder empty to keep backups in the data folder.")
    return str(e)[:300]


# Where an admin may point the backups (Settings › Backups): the data folder and the usual places for disks and
# shares. Change it with the environment variable NEXUS_BACKUP_ROOTS (folders separated by ":").
DEFAULT_ROOTS = ("/mnt", "/media", "/srv", "/home", "/backup", "/backups", "/var/backups")


def allowed_roots(data_dir: Path | str) -> list[str]:
    extra = os.environ.get("NEXUS_BACKUP_ROOTS") or os.environ.get("VALCOACH_BACKUP_ROOTS", "")
    roots = [x for x in extra.split(os.pathsep) if x.strip()] if extra.strip() else list(DEFAULT_ROOTS)
    return [os.path.realpath(data_dir)] + [os.path.realpath(r.strip()) for r in roots if r.strip().startswith("/")]


def clean_folder(raw: str, data_dir: Path | str) -> tuple[Path | None, str]:
    """An admin's backup folder: a full path without "..", inside one of the allowed roots. -> (path, why not)"""
    raw = str(raw or "").strip()
    if not raw or "\x00" in raw or not os.path.isabs(os.path.expanduser(raw)):
        return None, "Backup folder: give the full path, e.g. /mnt/nas/nexus-backups"
    if ".." in Path(raw).parts:
        return None, "Backup folder: a full path without “..”"
    real = os.path.realpath(os.path.expanduser(raw))
    for root in allowed_roots(data_dir):
        if root != "/" and real.startswith(root + os.sep):     # a folder inside an allowed root
            return Path(real), ""
    return None, ("Backup folder: only inside " + ", ".join(DEFAULT_ROOTS) +
                  " or the data folder (other places: the environment variable NEXUS_BACKUP_ROOTS)")


def check_folder(folder: Path | str, data_dir: Path | str) -> str:
    """'' when Nexus can write backups to this folder, else why not (for Settings)."""
    d, why = clean_folder(str(folder), data_dir)
    if d is None:
        return why
    if not d.is_dir():
        return f"Backup folder not found on this server: {folder}"
    probe = d / f".nexus-write-test-{os.getpid()}"
    try:
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as e:
        return explain(e, folder)
    return ""


def list_backups(store) -> list[dict]:
    d = backup_dir(store)
    if not d.is_dir():
        return []
    out = []
    found = [f for p in (PREFIX, OLD_PREFIX) for f in d.glob(f"{p}*.tar.gz")]
    for f in sorted(found, key=lambda f: f.name.split("-backup-", 1)[1], reverse=True):     # by the date stamp
        try:
            out.append({"name": f.name, "size": f.stat().st_size, "time": f.stat().st_mtime})
        except OSError:
            continue
    return out


def make_backup(store) -> Path:
    data = store.data_dir
    dest = backup_dir(store)
    dest.mkdir(parents=True, exist_ok=True)
    name = f"{PREFIX}{datetime.now().strftime('%Y-%m-%d_%H%M')}.tar.gz"
    if (dest / name).exists():                     # 5.90: a second one in the same minute keeps the first
        name = f"{PREFIX}{datetime.now().strftime('%Y-%m-%d_%H%M%S')}.tar.gz"
    out = dest / name
    tmp = dest / (name + ".part")
    with tempfile.TemporaryDirectory() as td:
        snap = Path(td) / "nexus.db"
        src = sqlite3.connect(store.db_path)
        dst = sqlite3.connect(snap)
        try:
            src.backup(dst)                     # consistent copy while the app keeps writing
        finally:
            dst.close()
            src.close()
        with tarfile.open(tmp, "w:gz", compresslevel=LEVEL) as tar:
            tar.add(snap, arcname="nexus.db")
            for p in sorted(data.iterdir()):
                if p.name in SKIP_DIRS or p.name.startswith(("nexus.db", "valcoach.db")) or p.resolve() == dest.resolve():
                    continue
                if p.is_file():
                    if p.suffix not in SKIP_SUFFIX:
                        tar.add(p, arcname=p.name)
                    continue

                def keep(ti: tarfile.TarInfo):
                    parts = set(Path(ti.name).parts)
                    if parts & SKIP_DIRS or Path(ti.name).suffix in SKIP_SUFFIX:
                        return None
                    return ti
                tar.add(p, arcname=p.name, filter=keep)
    tmp.replace(out)
    for old in list_backups(store)[_keep(store):]:   # newest first: drop the rest
        (dest / old["name"]).unlink(missing_ok=True)
    return out


COUNT_TABLES = ("users", "profiles", "teams", "jobs")


def verify(path: Path) -> dict:
    """5.2, the restore test: read the whole archive back (every file decompresses), take its database out to a
    temporary folder, let SQLite check it, and count what's in it. -> {ok, file, users, profiles, teams, jobs,
    files, folders, error}"""
    path = Path(path)
    out: dict = {"file": path.name, "ok": False}
    try:
        files, folders = 0, set()
        with tempfile.TemporaryDirectory() as td, tarfile.open(path, "r:gz") as tar:
            db = None
            for ti in tar:                              # reading every member proves the archive is whole
                if not ti.isfile():
                    continue
                files += 1
                parts = Path(ti.name).parts
                if len(parts) > 1:
                    folders.add(parts[0])
                f = tar.extractfile(ti)
                if ti.name == "nexus.db" and f is not None:
                    db = Path(td) / "nexus.db"
                    with open(db, "wb") as w:
                        while chunk := f.read(1 << 20):
                            w.write(chunk)
                elif f is not None:
                    while f.read(1 << 20):
                        pass
            if db is None:
                raise ValueError("the archive has no nexus.db")
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            try:
                check = con.execute("PRAGMA integrity_check").fetchone()[0]
                for t in COUNT_TABLES:
                    try:
                        out[t] = int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])   # noqa: S608 (fixed names)
                    except sqlite3.Error:
                        out[t] = None
            finally:
                con.close()
        out.update(files=files, folders=sorted(folders))
        if check != "ok":
            out["error"] = f"SQLite says the database is damaged: {str(check)[:200]}"
        elif not out.get("users"):
            out["error"] = "the database has no accounts"
        else:
            out["ok"] = True
    except (OSError, tarfile.TarError, EOFError, ValueError, sqlite3.Error) as e:
        out["error"] = f"{e.__class__.__name__}: {str(e)[:200]}"
    return out


def verify_newest(store) -> dict:
    """The restore test on the newest backup; remembered for Settings, the overview and the health page."""
    bs = list_backups(store)
    if not bs:
        res = {"ok": False, "at": time.time(), "error": "No backup to test yet."}
    else:
        t0 = time.time()
        res = dict(verify(backup_dir(store) / bs[0]["name"]), at=time.time(), secs=round(time.time() - t0, 1))
    store.set("backup_verify_last", json.dumps(res))
    return res


def last_verify(store) -> dict:
    try:
        return json.loads(store.get("backup_verify_last") or "{}")
    except ValueError:
        return {}


def run(store, verify_after: bool = False) -> dict:
    """Make a backup now; remember the result for Settings and the server overview. 5.2: verify_after runs the
    restore test on it right away (the nightly backup does)."""
    t0 = time.time()
    try:
        f = make_backup(store)
        res = {"ok": True, "at": time.time(), "file": f.name, "size": f.stat().st_size, "secs": round(time.time() - t0, 1)}
    except Exception as e:
        res = {"ok": False, "at": time.time(), "error": explain(e, backup_dir(store))[:600]}
    store.set("backup_last", json.dumps(res))
    if res["ok"] and verify_after:
        verify_newest(store)
    if res["ok"] and (store.get("backup_remote") or "").strip():        # 5.57: the off-site copy
        res["remote"] = copy_remote(store, backup_dir(store) / res["file"])
    return res


def last(store) -> dict:
    try:
        return json.loads(store.get("backup_last") or "{}")
    except ValueError:
        return {}


# ---------------------------------------------------------------- 5.57: an off-site copy
# After each backup, a copy of the archive goes to another machine, so a dead server disk (or a stolen box) can't take
# the backups with it. Two ways, both run as programs without a shell:
#   rclone:  a remote set up with `rclone config` as the user Nexus runs as, e.g.  nas:nexus-backups
#   scp:     an SSH target with a key (no password prompt) for that user, e.g.  backup@192.168.1.20:/srv/nexus
REMOTE_RCLONE = r"[A-Za-z0-9_.-]{1,40}:[A-Za-z0-9_./ -]{0,200}"
REMOTE_SCP = r"[A-Za-z0-9_.-]{1,32}@[A-Za-z0-9_.-]{1,253}:/[A-Za-z0-9_./ -]{0,200}"
REMOTE_TIMEOUT = 1800


def remote_kind(remote: str) -> str | None:
    """"scp", "rclone" or None (not a target Nexus takes)."""
    import re
    r = (remote or "").strip()
    if ".." in r or r.startswith("-"):
        return None
    if re.fullmatch(REMOTE_SCP, r):
        return "scp"
    if re.fullmatch(REMOTE_RCLONE, r):
        return "rclone"
    return None


def remote_command(remote: str, archive: Path) -> list[str] | None:
    k = remote_kind(remote)
    if k == "scp":
        return ["scp", "-B", "-q", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "--", str(archive), remote.strip().rstrip("/") + "/"]
    if k == "rclone":
        return ["rclone", "copy", "--", str(archive), remote.strip()]
    return None


def copy_remote(store, archive: Path, runner=None) -> dict:
    """Copies the archive to Settings › Backups › Off-site copy; remembered for Settings and the health page."""
    import shutil
    import subprocess
    remote = (store.get("backup_remote") or "").strip()
    res: dict = {"at": time.time(), "ok": False, "file": archive.name, "remote": remote}
    cmd = remote_command(remote, archive)
    if cmd is None:
        res["error"] = "No off-site target, or not one Nexus takes (rclone remote:folder or user@host:/folder)."
    elif runner is None and shutil.which(cmd[0]) is None:
        res["error"] = f"{cmd[0]} isn't installed on the server (sudo apt install {'openssh-client' if cmd[0] == 'scp' else 'rclone'})."
    else:
        t0 = time.time()
        try:
            run_ = runner or (lambda c: subprocess.run(c, capture_output=True, text=True, timeout=REMOTE_TIMEOUT))
            p = run_(cmd)
            if p.returncode == 0:
                res.update(ok=True, secs=round(time.time() - t0, 1))
            else:
                res["error"] = (p.stderr or p.stdout or f"{cmd[0]} ended with {p.returncode}").strip()[-400:]
        except (OSError, subprocess.SubprocessError) as e:
            res["error"] = f"{e.__class__.__name__}: {str(e)[:300]}"
    store.set("backup_remote_last", json.dumps(res))
    return res


def last_remote(store) -> dict:
    try:
        return json.loads(store.get("backup_remote_last") or "{}")
    except ValueError:
        return {}


def tick(store, now: datetime | None = None) -> bool:
    """Once a night from 04:00 (after the nightly sync); catches up later if the server was off."""
    if store.get("backup_on") != "1":
        return False
    now = now or datetime.now()
    l = last(store)
    done_today = l.get("at") and datetime.fromtimestamp(l["at"]).date() == now.date() and l.get("ok")
    tried_recently = l.get("at") and time.time() - l["at"] < 3600
    if now.hour >= 4 and not done_today and not tried_recently:
        run(store, verify_after=True)
        return True
    return False


# ---------------------------------------------------------------- 5.90: bring back one player or one team
def restore_part(store, name: str, kind: str, oid: int) -> dict:
    """From one backup, put back one player's (profiles/<id>/) or one team's (teams/<id>/) documents and files, and for
    a team its settings (the teams row's sync column: goals, calls, ratings...). Everything else stays as it is.
    A fresh backup is made first, so this can be undone. -> {ok, docs, files, error}"""
    if kind not in ("player", "team"):
        return {"ok": False, "error": "player or team"}
    known = next((b["name"] for b in list_backups(store) if b["name"] == name), None)   # the server's own file name
    if known is None:
        return {"ok": False, "error": "no such backup"}
    oid = int(oid)
    prefix = f"{'profiles' if kind == 'player' else 'teams'}/{oid}/"
    archive = backup_dir(store) / known
    out = {"ok": False, "docs": 0, "files": 0}
    try:
        import shutil
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src.tar.gz"
            shutil.copyfile(archive, src)              # first: the undo backup below may get the same name (same minute)
            run(store)                                 # undo point
            out.update(_restore_from(store, src, prefix, kind, oid, Path(td)))
        out["ok"] = True
    except (OSError, tarfile.TarError, EOFError, ValueError, sqlite3.Error) as e:
        out["error"] = f"{e.__class__.__name__}: {str(e)[:200]}"
    return out


def _restore_from(store, archive: Path, prefix: str, kind: str, oid: int, td: Path) -> dict:
    out = {"docs": 0, "files": 0}
    data = Path(store.data_dir).resolve()
    with tarfile.open(archive, "r:gz") as tar:
        db = None
        for ti in tar:
            if ti.name == "nexus.db" and ti.isfile():
                f = tar.extractfile(ti)
                db = Path(td) / "nexus.db"
                with open(db, "wb") as w:
                    while chunk := f.read(1 << 20):
                        w.write(chunk)
            elif ti.isfile() and ti.name.startswith(prefix) and ".." not in Path(ti.name).parts:
                dest = (data / ti.name).resolve()
                if not str(dest).startswith(str(data) + "/"):
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                f = tar.extractfile(ti)
                with open(dest, "wb") as w:
                    while chunk := f.read(1 << 20):
                        w.write(chunk)
                out["files"] += 1
        if db is None:
            raise ValueError("the archive has no nexus.db")
        old = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        live = sqlite3.connect(store.db_path, timeout=30)
        try:
            try:
                rows = old.execute("SELECT key, body, updated FROM docs WHERE key LIKE ?", (prefix + "%",)).fetchall()
            except sqlite3.Error:
                rows = []
            with live:
                live.execute("DELETE FROM docs WHERE key LIKE ?", (prefix + "%",))
                live.executemany("INSERT OR REPLACE INTO docs (key, body, updated) VALUES (?, ?, ?)", rows)
                if kind == "team":
                    r = old.execute("SELECT sync FROM teams WHERE id = ?", (oid,)).fetchone()
                    if r:
                        live.execute("UPDATE teams SET sync = ? WHERE id = ?", (r[0], oid))
            out["docs"] = len(rows)
        finally:
            old.close()
            live.close()
    return out
