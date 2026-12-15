"""Nexus updates itself to the newest release (a vX.Y.Z tag), like vrfkit does (vrfkit_update.py).

Run by deploy/nexus-self-update.service: once a week by its timer, and any time by Update now on Admin › Server or
Settings › Update, which leaves data/.update-requested for nexus-self-update.path (the web app runs in a sandbox that
can't write the code or restart itself, so it only asks). One check:
1. `git fetch --tags`; the newest vX.Y.Z tag newer than the running version, else "up to date". Only releases, never
   plain main commits: what's merged but not released isn't installed. Only tags on origin's main branch count
   (release-tag.yml tags merged main commits): a tag pushed on any other branch is skipped and shown, never installed.
   NEXUS_UPDATE_BRANCH picks another branch.
2. It waits while a coaching job runs (a restart would stop it) and refuses with local changes in the repo or when the
   release isn't a fast-forward of what's checked out (someone changed the code by hand).
3. A backup first (when backups are switched on; a failed backup stops the update).
4. `git merge --ff-only <tag>`, `pip install -e .`, then a check that the new code starts (imports the web app and
   reports the new version). If any of it fails, it goes back to the commit before and installs that again.
5. On success it leaves data/.restart-needed; the service's ExecStartPost restarts nexus (and nexus-worker);
   `nexus self-update` by hand prints the restart command.

The last result is in data/nexus_update.json (Admin › Server)."""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import time
from pathlib import Path

log_ = logging.getLogger("nexus.self_update")
STATE_FILE = "nexus_update.json"
RESTART_FLAG = ".restart-needed"
RUNNING_FILE = ".running-version"     # 5.106.2: the version the web app runs (it writes it when it starts)
TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


class UpdateError(Exception):
    pass


TIMER = "nexus-self-update.timer"
SERVICE = "nexus-self-update.service"
WATCH = "nexus-self-update.path"
REQUEST_FILE = ".update-requested"   # Update now on the web writes it; nexus-self-update.path starts the service


def unit(name: str) -> dict:
    """A systemd unit as systemd sees it: {"active": bool, "next": "...", "last": "..."} (systemd's own time text,
    e.g. "Tue 2026-12-15 09:44:06 CET"; next/last only for timers); {} when systemd or the unit isn't there.
    Read-only, no root."""
    try:
        r = subprocess.run(["systemctl", "show", name, "-p", "ActiveState", "-p", "LoadState",
                            "-p", "NextElapseUSecRealtime", "-p", "LastTriggerUSec"],
                           capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    v = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    if r.returncode != 0 or v.get("LoadState") != "loaded":
        return {}
    last = v.get("LastTriggerUSec", "").strip()
    return {"active": v.get("ActiveState") == "active", "state": v.get("ActiveState", ""),
            "next": v.get("NextElapseUSecRealtime", "").strip(), "last": "" if last in ("", "n/a") else last}


def running() -> bool:
    """5.106.1: the update service is working right now (a oneshot service is "activating" until it's done)."""
    return unit(SERVICE).get("state") in ("activating", "deactivating", "reloading")


def timer() -> dict:
    return unit(TIMER)


def request(data_dir: Path, who: str = "") -> None:
    """Update now: ask the update service (outside the web app's sandbox, which can't write the code) to run."""
    from . import atomic
    atomic.write_json(Path(data_dir) / REQUEST_FILE, {"at": int(time.time()), "by": who})


STALE_S = 120            # a request the update service hasn't picked up by then: something's wrong with its units


def requested(data_dir: Path) -> dict | None:
    """The waiting Update now request, with "stale": True once nobody picked it up for STALE_S (the service
    removes the file the moment it starts, so normally it's gone within seconds)."""
    try:
        d = json.loads((Path(data_dir) / REQUEST_FILE).read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict):
        return None
    return {**d, "stale": time.time() - float(d.get("at") or 0) > STALE_S}


def progress(data_dir: Path) -> dict | None:
    """5.106.1: what the web pages wait for: {"step": "requested" | "running", ...} while Update now is waiting for
    the service or the service is still installing (it takes the request at its start, so the request alone isn't
    enough to know it's done); None when nothing is going on. A request nobody picked up keeps "stale"."""
    if running():
        return {"step": "running", "stale": False}
    req = requested(data_dir)
    return {**req, "step": "requested"} if req else None


BACKUP_FRESH_S = 24 * 3600


def backup_first(store, now: float | None = None) -> bool:
    """5.108: back up before this update? Settings › Backups › Before an update: "always", "day" (only when the
    last good backup is older than BACKUP_FRESH_S, so ten updates in a day make one backup) or "never". Only
    when backups are on at all."""
    if store.get("backup_on") != "1":
        return False
    how = store.get("backup_before_update") or "day"
    if how == "never":
        return False
    if how == "always":
        return True
    try:
        last = json.loads(store.get("backup_last") or "{}")
    except ValueError:
        last = {}
    fresh = last.get("ok") and (now or time.time()) - float(last.get("at") or 0) < BACKUP_FRESH_S
    return not fresh


def mark_running(data_dir: Path, version: str) -> None:
    """The web app at its start: which version this process runs (the update service compares it with the code)."""
    from . import atomic
    try:
        atomic.write_json(Path(data_dir) / RUNNING_FILE, {"version": version, "pid": os.getpid(), "at": int(time.time())})
    except OSError:
        pass


def running_version(data_dir: Path) -> str:
    try:
        d = json.loads((Path(data_dir) / RUNNING_FILE).read_text())
        return str(d.get("version") or "") if isinstance(d, dict) else ""
    except (OSError, ValueError):
        return ""


def state(data_dir: Path) -> dict:
    try:
        return json.loads((Path(data_dir) / STATE_FILE).read_text())
    except (OSError, ValueError):
        return {}


def _save(data_dir: Path, st: dict) -> None:
    p = Path(data_dir) / STATE_FILE
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(st, indent=1))
    os.replace(tmp, p)


def _git(repo: Path, *args: str, timeout: int = 120) -> str:
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise UpdateError(f"git {args[0]}: {e}")
    if r.returncode != 0:
        raise UpdateError(f"git {args[0]}: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def version_tuple(v: str) -> tuple[int, int, int] | None:
    m = TAG_RE.match(v if v.startswith("v") else "v" + v)
    return tuple(int(x) for x in m.groups()) if m else None


def branch() -> str:
    return os.environ.get("NEXUS_UPDATE_BRANCH") or "main"


def on_branch(repo: Path, tag: str) -> bool:
    """Is the tag's commit part of origin's release branch?"""
    try:
        _git(repo, "merge-base", "--is-ancestor", tag, f"origin/{branch()}")
        return True
    except UpdateError:
        return False


def release_tag(repo: Path, current: str, tags: list[str]) -> tuple[str | None, list[str]]:
    """The newest tag newer than `current` that is on the release branch; and the newer ones skipped (not on it)."""
    now = version_tuple(current) or (0, 0, 0)
    newer = sorted((t for t in tags if (version_tuple(t) or (0, 0, 0)) > now), key=version_tuple, reverse=True)
    skipped = []
    for t in newer:
        if on_branch(repo, t):
            return t, skipped
        skipped.append(t)
    return None, skipped


def newest_tag(tags: list[str]) -> str | None:
    vs = [(version_tuple(t), t) for t in tags if version_tuple(t)]
    return max(vs)[1] if vs else None


def _pip(repo: Path) -> None:
    try:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-e", str(repo)], capture_output=True,
                           text=True, timeout=1800)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise UpdateError(f"pip install: {e}")
    if r.returncode != 0:
        last = [ln for ln in (r.stderr or r.stdout).splitlines() if ln.strip()][-3:]
        raise UpdateError("pip install failed: " + " · ".join(last)[:400])


def _starts(repo: Path, want: str) -> None:
    """The new code imports (the web app included) and says the new version, in a fresh Python."""
    code = "import nexus, nexus.web, nexus.cli; print(nexus.__version__)"
    try:
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120, cwd=str(repo))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise UpdateError(f"the new version doesn't start: {e}")
    if r.returncode != 0:
        raise UpdateError("the new version doesn't start: " + ((r.stderr or "").strip().splitlines() or ["?"])[-1][:300])
    got = ((r.stdout or "").strip().splitlines() or [""])[-1]
    if got != want:
        raise UpdateError(f"the new code says version {got or '?'}, not {want} (the release's version files disagree)")


def run(repo: Path, data_dir: Path, current: str, store=None, dry_run: bool = False) -> dict:
    """One check (see the module docstring). -> the state written to data/nexus_update.json."""
    repo, data_dir = Path(repo), Path(data_dir)
    st = state(data_dir)
    now = int(time.time())
    st.update(checked=now, current=current)
    try:
        _git(repo, "fetch", "--quiet", "--tags", "origin", timeout=120)
        tags = _git(repo, "tag", "--list", "v*").split()
        tag, skipped = release_tag(repo, current, tags)
        st.update(latest=tag or newest_tag(tags) or "", skipped=skipped)
        if skipped:
            log_.warning("skipped tags that aren't on origin/%s: %s", branch(), ", ".join(skipped))
        if not tag:
            st.update(result="up to date" + (f" ({', '.join(skipped)} not on {branch()}: skipped)" if skipped else ""),
                      error="")
            old = running_version(data_dir)
            if old and old != current and not dry_run:
                # 5.106.2: the code is newer than what the web app runs (updated without its restart, e.g. by hand
                # or a restart that didn't happen): restart it now
                (data_dir / RESTART_FLAG).write_text(current)
                st.update(result=f"up to date ({current}), but the server still ran {old}: restarting it")
                log_.info("code is %s but the web app runs %s: restart", current, old)
            return st
        if dry_run:
            st.update(result=f"{tag} available, not installed (dry run)", error="")
            return st
        if store is not None and store.jobs_with_status("running"):
            st.update(result=f"{tag} waits: a coaching job is running", error="")
            return st
        if _git(repo, "status", "--porcelain", "--untracked-files=no"):
            raise UpdateError("the repo has local changes (git status): not touching it")
        head = _git(repo, "rev-parse", "HEAD")
        try:
            _git(repo, "merge-base", "--is-ancestor", "HEAD", tag)
        except UpdateError:
            raise UpdateError(f"{tag} isn't a fast-forward of the checked-out code (changed by hand?)")
        if store is not None and backup_first(store):
            from .web import backup
            b = backup.run(store)
            if not b.get("ok"):
                raise UpdateError(f"the backup before the update failed: {b.get('error', '')[:200]}")
            st["backup"] = b.get("file", "")
        elif store is not None:
            st["backup"] = ""
        try:
            _git(repo, "merge", "--ff-only", "--quiet", tag)
            _pip(repo)
            _starts(repo, tag[1:])
        except UpdateError as e:
            log_.warning("update to %s failed, going back to %s: %s", tag, head[:7], e)
            try:
                _git(repo, "reset", "--hard", "--quiet", head)
                _pip(repo)
            except UpdateError as e2:
                raise UpdateError(f"{e}; going back failed too: {e2}")
            raise UpdateError(f"{e} (went back to {current})")
        (data_dir / RESTART_FLAG).write_text(tag)
        st.update(result=f"updated to {tag}", previous=current, updated=now, error="")
        log_.info("Nexus updated %s -> %s", current, tag)
    except UpdateError as e:
        st.update(result=f"failed, {current} stays in use", error=str(e))
        log_.warning("Nexus update failed: %s", e)
    finally:
        if not dry_run:
            _save(data_dir, st)
    return st
