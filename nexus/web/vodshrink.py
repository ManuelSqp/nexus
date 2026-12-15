"""5.110: a match video from the Nexus app is made small once its report is done.

The Nexus app uploads each match as the full recording (often several GB: 1080p+, high bitrate). After the report
is done, its highlights are cut as clips first (report_tools.cut_highlights), then this makes a small copy of the
match video (720p, 30 fps, H.264 CRF 30, about 5 % of the size) next to the report, points the report at it and
deletes the full recording. So the clips stay, and every ▶ Watch button in the report still works, on the small
copy. On by default (Admin › Storage › "Make the app's match videos small"). Videos that no report used are left
to the existing rule (Keep videos from the Nexus app ... days).

Older reports are done too, one at a time by the scheduler (tick), so the recordings already on the server shrink.
"""
from __future__ import annotations

import logging
import subprocess
import threading
from pathlib import Path

log = logging.getLogger(__name__)

HEIGHT = 720
FPS = 30
CRF = 30
TIMEOUT_S = 3 * 3600
_busy = threading.Lock()


def on(store) -> bool:
    return store.get("shrink_app_vods") != "0"


def is_app_recording(store, path: Path | None) -> bool:
    """A full recording the Nexus app uploaded (data/companion/<user>/<match>.mp4), not a small copy already."""
    if path is None:
        return False
    try:
        return Path(path).resolve().is_relative_to((store.data_dir / "companion").resolve())
    except OSError:
        return False


def encode(src: Path, dest: Path) -> Path:
    """The small copy: 720p, 30 fps, H.264 CRF 30 (veryfast), AAC 96k, ready to seek in a browser."""
    from .report_tools import ffmpeg
    exe = ffmpeg()
    if not exe:
        raise RuntimeError("ffmpeg isn't installed")
    tmp = dest.with_suffix(".part.mp4")
    cmd = [exe, "-y", "-loglevel", "error", "-i", str(src),
           "-vf", f"scale=-2:'min({HEIGHT},ih)',fps={FPS}", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(CRF),
           "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(tmp)]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg took too long")
    if p.returncode != 0 or not tmp.is_file() or tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg failed: " + p.stderr.decode(errors="replace")[-200:])
    tmp.replace(dest)
    return dest


def shrink(store, job_id: str) -> bool:
    """Make this report's app recording small (see the module docstring). -> True when it did."""
    from . import companion
    j = store.job(job_id)
    if j is None or j.status != "done" or not j.vod_path or not on(store):
        return False
    src = store.resolve(j.vod_path)
    jp = store.resolve(j.json_path) if j.json_path else None
    if src is None or jp is None or not is_app_recording(store, src):
        return False
    from .report_tools import _cutting
    if job_id in _cutting:
        return False                                   # its highlights are being cut from it right now
    if not _busy.acquire(blocking=False):
        return False                                   # one at a time: the next tick takes the next one
    try:
        dest = Path(jp).parent / "vod.mp4"
        try:
            encode(src, dest)
        except (RuntimeError, OSError) as e:
            log.warning("match video of report %s not made small: %s", job_id, e)
            return False
        before = _mb(src)
        for other in store.jobs_using_vod(j.vod_path):   # every report of this recording: the small copy
            store.update_job(other.id, vod_path=str(dest))
        src.unlink(missing_ok=True)
        companion.forget(store, src)
        log.info("match video of report %s made small: %s -> %s", job_id, before, _mb(dest))
        return True
    finally:
        _busy.release()


def _mb(p: Path) -> str:
    try:
        return f"{p.stat().st_size / 1048576:.0f} MB"
    except OSError:
        return "gone"


def next_job(store) -> str | None:
    """The oldest finished report still pointing at a full app recording."""
    from .report_tools import _cutting
    for j in store.jobs_with_status("done"):
        if j.id not in _cutting and j.vod_path and is_app_recording(store, store.resolve(j.vod_path)):
            return j.id
    return None


def tick(store) -> None:
    """The scheduler, every few minutes: one older report at a time, in its own thread (it takes minutes)."""
    if not on(store) or _busy.locked():
        return
    jid = next_job(store)
    if jid:
        threading.Thread(target=shrink, args=(store, jid), daemon=True, name="vod-shrink").start()
