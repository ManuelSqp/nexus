"""One round of work: playlists into KovaaK's, new scores to Nexus, matches out of Medal recordings, replay files,
VALORANT's settings (4.71).
The app runs this every few minutes (and on "Sync now"); it only touches what changed since the last round."""
from __future__ import annotations

import shutil
import tempfile
import time
from datetime import date
from pathlib import Path

from . import __version__, demos, gamelog, kovaaks, medal, valsettings
from .api import Api, ApiError
from .config import Settings

WAIT_FOR_MATCH_DATA_S = 6 * 3600    # Riot's data can take a few minutes; after this a recording counts as done
STATS_BATCH = 50
KEEP_PLAYLISTS_DAYS = 30            # the coach's own older playlist files are removed after this


def playlists(s: Settings, api: Api, log) -> None:
    today = date.today().isoformat()
    if not (s.put_playlists and s.kovaaks_dir and s.player_id) or s.last_playlists == today:
        return
    folder = kovaaks.playlists_dir(Path(s.kovaaks_dir))
    files = api.playlists(s.player_id)
    written = kovaaks.write_playlists(folder, files)
    s.last_playlists = today
    if written:
        log(f"KovaaK's: new playlists {', '.join(written)}")
    # tidy up: only the coach's own files (nexus_<kind>_DD-MM-YYYY.json, valcoach_… before 4.5), older than a month
    for f in [*folder.glob("nexus_*_??-??-????.json"), *folder.glob("valcoach_*_??-??-????.json")]:
        try:
            if time.time() - f.stat().st_mtime > KEEP_PLAYLISTS_DAYS * 86400:
                f.unlink()
        except OSError:
            pass


def scores(s: Settings, api: Api, log) -> None:
    if not (s.send_scores and s.kovaaks_dir and s.player_id):
        return
    new = kovaaks.new_stats(kovaaks.stats_dir(Path(s.kovaaks_dir)), set(s.stats_sent), s.since)
    for i in range(0, len(new), STATS_BATCH):
        part = new[i:i + STATS_BATCH]
        r = api.send_stats(s.player_id, part)
        s.stats_sent += [f.name for f in part]
        if r.get("new"):
            log(f"KovaaK's: {r['new']} new score{'s' if r['new'] != 1 else ''} sent")


def recordings(s: Settings, api: Api, ffmpeg: str, log, now: float | None = None, workdir: Path | None = None) -> None:
    if not (s.upload_matches and s.medal_dir and s.player_id):
        return
    now = now or time.time()
    todo = [r for r in medal.find(Path(s.medal_dir), s.since, now)
            if s.recordings.get(r.name, {}).get("state") not in ("done", "skipped")]
    if not todo:
        return
    matches = api.matches(s.player_id)
    for rec in todo:
        state = s.recordings.setdefault(rec.name, {"state": "waiting", "matches": []})
        length = medal.duration(ffmpeg, rec.path)
        if length is None:
            state.update(state="skipped", why="the video can't be read")
            log(f"Medal: {rec.name}: the video can't be read, skipped")
            continue
        if not medal.clock_fits(rec, length):
            state.update(state="skipped", why="the start time and length don't fit (did Medal pause the recording?)")
            log(f"Medal: {rec.name}: start time and length don't fit, skipped (did Medal pause?)")
            continue
        found = [m for m in medal.matches_in(rec, matches)
                 if not m.get("has_clip") and m["match_id"] not in state["matches"]
                 and (m.get("coachable") or not s.only_coachable)]
        for m in found:
            with tempfile.TemporaryDirectory(dir=workdir) as tmp:
                out = Path(tmp) / f"{m['match_id']}.mp4"
                log(f"Medal: cutting {m['map']} ({m['score']}) out of {rec.name}")
                medal.cut(ffmpeg, rec.path, out, m["cut_from"], m["cut_length"])
                mb = out.stat().st_size / 1024 ** 2
                log(f"Medal: uploading {m['map']} ({mb:.0f} MB)")
                api.upload_clip(s.player_id, m["match_id"], out, rec.name)
            state["matches"].append(m["match_id"])
            s.last_upload = {"name": f"{m['map']} {m['score']}".strip(), "at": time.time()}
            log(f"Medal: {m['map']} {m['score']} is ready on its coach page")
        if now - rec.end > WAIT_FOR_MATCH_DATA_S:
            state["state"] = "done"


# Every sync (5 minutes) reads VALORANT's two files and sends them when they changed. 5.21.1: unchanged ones go again
# every hour (was a week), so what a new Nexus takes from them (5.21: all your crosshairs) is there within the hour.
GAME_SETTINGS_RESEND_S = 3600


def game_settings(s: Settings, api: Api, log, now: float | None = None, base: Path | None = None) -> None:
    """VALORANT's sens, crosshair and keys to the trainer when they changed (4.71). 4.90: from VALORANT's files
    only (valsettings.py); nothing found: nothing to do."""
    if not (s.send_game_settings and s.player_id):
        return
    now = now or time.time()
    d = valsettings.read(base)
    if not d:
        return
    key = f"{s.player_id}:{valsettings.digest(d)}"
    if key == s.game_settings_sent and now - s.game_settings_at < GAME_SETTINGS_RESEND_S:
        return
    r = api.send_game_settings(s.player_id, d)
    s.game_settings_sent, s.game_settings_at = key, now
    if r.get("changed"):
        log("VALORANT settings: " + ", ".join(r["changed"]) + (" (in the trainer now)" if r.get("applied") else " (the trainer keeps its own)"))


GAME_LOG_KEEP = 400


def game_log(s: Settings, api: Api, log, base: Path | None = None) -> None:
    """The match IDs in VALORANT's log that Nexus wasn't sent yet (4.90): custom games (scrims) get onto Nexus
    that way. Only IDs and times; the server loads the matches from HenrikDev."""
    if not (s.send_game_log and s.player_id):
        return
    sent = set(s.game_log_sent)
    todo = [x for x in gamelog.read(base) if x["id"] not in sent]
    if not todo:
        return
    r = api.send_game_log(s.player_id, todo)
    s.game_log_sent = (s.game_log_sent + [x["id"] for x in todo])[-GAME_LOG_KEEP:]
    s.game_log_at = time.time()
    if r.get("new"):
        log(f"VALORANT's log: {r['new']} match{'es' if r['new'] != 1 else ''} for Nexus to load (custom games too)")


RETRY_S = 3 * 86400        # a file the server couldn't read is tried again after this (a server fix may help)
RETRY_BUSY_S = 15 * 60     # one that failed on the way (the server busy or not reachable, a timeout) sooner


def replays(s: Settings, api: Api, log, now: float | None = None) -> None:
    """Every replay file in VALORANT's Demos folder to Nexus, whatever the mode (4.9; 4.44: all of them, not
    only new ones). Each file is sent once. One of a patch the server's vrfkit can't read yet is kept by the
    server and read later ("waiting"); one it couldn't read for another reason is tried again after RETRY_S."""
    if not (s.send_replays and s.demos_dir):
        return
    now = now or time.time()

    def due(f) -> bool:
        st = s.replays.get(demos.key(f))
        wait = RETRY_BUSY_S if (st or {}).get("busy") else RETRY_S
        return st is None or (st.get("state") == "skipped" and now - st.get("at", 0) > wait)
    # newest first: the replay you just downloaded is the one you want to look at, and an old one that keeps
    # failing never holds up the others
    todo = [f for f in reversed(demos.find(Path(s.demos_dir), 0, now)) if due(f)]
    if not todo:
        return
    have = api.replays_have(sorted({demos.match_id(f) for f in todo} - {""}))
    for f in todo:
        k, mid = demos.key(f), demos.match_id(f)
        if mid and mid in have:
            s.replays[k] = {"state": "done", "match_id": mid, "why": "already on the server"}
            continue
        mb = f.stat().st_size / 1024 ** 2
        log(f"Replay: uploading {f.name} ({mb:.0f} MB)")
        try:
            info = api.upload_replay(f)
        except ApiError as e:
            if e.status in (400, 409, 413, 422):           # the server can't use this file now: try again later
                s.replays[k] = {"state": "skipped", "match_id": mid, "why": str(e), "at": now}
                log(f"Replay: {f.name} skipped: {e}")
                continue
            if e.status == 401:
                raise
            # the server busy or not reachable, a proxy timeout (502/504): this file again in 15 minutes, and on
            # with the next one instead of stopping all replays here
            s.replays[k] = {"state": "skipped", "match_id": mid, "why": str(e), "at": now, "busy": True}
            log(f"Replay: {f.name} not sent this time ({e}), again in {RETRY_BUSY_S // 60} minutes")
            continue
        except OSError as e:                               # the file went away or is locked by the game
            log(f"Replay: {f.name} not readable right now ({e})")
            continue
        if info.get("pending"):                            # kept on the server until vrfkit reads its patch
            s.replays[k] = {"state": "done", "match_id": mid, "why": f"waiting for vrfkit (patch {info.get('patch', '?')})"}
            log(f"Replay: {f.name} is on Nexus, read once vrfkit supports patch {info.get('patch', '?')}")
            continue
        s.replays[k] = {"state": "done", "match_id": info.get("match_id", mid)}
        log(f"Replay: {info.get('players', '?')} players, {info.get('rounds', '?')} rounds are on Nexus now")


KEEP_CHOICES = (0, 3, 7, 14, 30)


def cleanup_recordings(s: Settings, log, now: float | None = None) -> int:
    """5.00, only when switched on (This PC › Medal): delete Medal's session recordings medal_keep_days after the
    app is done with them (every match in them uploaded). Recordings it skipped or still waits on, and Medal's
    own clips, are never touched. -> how many were deleted."""
    if not (s.medal_keep_days and s.medal_dir):
        return 0
    now = now or time.time()
    n = 0
    for f in medal.session_files(Path(s.medal_dir)):
        if s.recordings.get(f.name, {}).get("state") != "done":
            continue
        try:
            st = f.stat()
            if now - st.st_mtime < s.medal_keep_days * 86400:
                continue
            f.unlink()
        except OSError as e:
            log(f"Medal: {f.name} couldn't be deleted ({e.__class__.__name__})")
            continue
        n += 1
        log(f"Medal: deleted {f.name} ({st.st_size / 1024 ** 3:.1f} GB), its matches are on Nexus")
    return n


def medal_size(s: Settings) -> tuple[int, float, dict | None]:
    """(session recordings, their size in GB, the newest {name, at}) in Medal's folder."""
    files, size, last = 0, 0, None
    for f in medal.session_files(Path(s.medal_dir)) if s.medal_dir else ():
        try:
            st = f.stat()
        except OSError:
            continue
        files += 1
        size += st.st_size
        start = medal.start_of(f.name)
        if start and (last is None or start > last["at"]):
            last = {"name": f.name, "at": start}
    return files, round(size / 1024 ** 3, 1), last


def status_report(s: Settings, ffmpeg: str, version: str) -> dict:
    """What the app tells Nexus about itself (5.00, the recording check): folders found, ffmpeg, the last session
    recording and upload. No paths, no file names other than Medal's recording name."""
    files, gb, last = medal_size(s)
    skipped = [x for x in s.recordings.values() if x.get("state") == "skipped"]
    ff = bool(ffmpeg) and (Path(ffmpeg).is_file() or shutil.which(ffmpeg) is not None)

    def folder_ok(path: str) -> bool:
        return bool(path) and Path(path).is_dir()
    return {
        "version": version, "player_id": s.player_id, "upload_matches": s.upload_matches, "send_replays": s.send_replays,
        "notify": s.notify, "medal_ok": folder_ok(s.medal_dir), "demos_ok": folder_ok(s.demos_dir),
        "kovaaks_ok": folder_ok(s.kovaaks_dir), "ffmpeg_ok": ff, "medal_files": files,
        "medal_gb": gb, "medal_keep_days": s.medal_keep_days,
        "waiting": sum(1 for x in s.recordings.values() if x.get("state") == "waiting"),
        "skipped": len(skipped), "last_skip": (skipped[-1].get("why") or "") if skipped else "",
        "uploaded": sum(len(x.get("matches", [])) for x in s.recordings.values()),
        "replays_sent": sum(1 for x in s.replays.values() if x.get("state") == "done"),
        "last_recording": last, "last_upload": s.last_upload or None,
    }


def send_status(s: Settings, api: Api, ffmpeg: str, version: str) -> None:
    try:
        api.send_status(status_report(s, ffmpeg, version))
    except ApiError as e:
        if e.status in (401,):
            raise
        # a Nexus before 5.00 doesn't know the status (404): nothing to say about it


def run_once(s: Settings, api: Api, ffmpeg: str, log, workdir: Path | None = None) -> bool:
    """Everything once. -> False when the server says the device isn't logged in anymore."""
    # replay files before the recordings: they're small and quick, a recording can take long to cut and send
    for step in (lambda: playlists(s, api, log), lambda: scores(s, api, log), lambda: replays(s, api, log),
                 lambda: recordings(s, api, ffmpeg, log, workdir=workdir),
                 lambda: game_settings(s, api, log), lambda: game_log(s, api, log),
                 lambda: cleanup_recordings(s, log), lambda: send_status(s, api, ffmpeg, __version__)):
        try:
            step()
        except ApiError as e:
            if e.status == 401:
                log("Logged out by the server: log in again")
                return False
            log(f"Nexus: {e}")
        except (OSError, RuntimeError) as e:
            log(f"Error: {e}")
    return True
