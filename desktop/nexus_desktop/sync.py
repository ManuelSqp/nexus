"""One round of work: playlists into KovaaK's, new scores to Nexus, matches out of Medal recordings, replay files,
VALORANT's settings (4.71).
The app runs this every few minutes (and on "Sync now"); it only touches what changed since the last round."""
from __future__ import annotations

import tempfile
import time
from datetime import date
from pathlib import Path

from . import demos, gamelog, kovaaks, medal, valsettings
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
            log(f"Medal: {m['map']} {m['score']} is ready on its coach page")
        if now - rec.end > WAIT_FOR_MATCH_DATA_S:
            state["state"] = "done"


GAME_SETTINGS_RESEND_S = 7 * 86400  # unchanged settings are sent again after a week (a new player picked, a server restored)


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


def replays(s: Settings, api: Api, log, now: float | None = None) -> None:
    """Every replay file in VALORANT's Demos folder to Nexus, whatever the mode (4.9; 4.44: all of them, not
    only new ones). Each file is sent once. One of a patch the server's vrfkit can't read yet is kept by the
    server and read later ("waiting"); one it couldn't read for another reason is tried again after RETRY_S."""
    if not (s.send_replays and s.demos_dir):
        return
    now = now or time.time()

    def due(f) -> bool:
        st = s.replays.get(demos.key(f))
        return st is None or (st.get("state") == "skipped" and now - st.get("at", 0) > RETRY_S)
    todo = [f for f in demos.find(Path(s.demos_dir), 0, now) if due(f)]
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
            raise
        if info.get("pending"):                            # kept on the server until vrfkit reads its patch
            s.replays[k] = {"state": "done", "match_id": mid, "why": f"waiting for vrfkit (patch {info.get('patch', '?')})"}
            log(f"Replay: {f.name} is on Nexus, read once vrfkit supports patch {info.get('patch', '?')}")
            continue
        s.replays[k] = {"state": "done", "match_id": info.get("match_id", mid)}
        log(f"Replay: {info.get('players', '?')} players, {info.get('rounds', '?')} rounds are on Nexus now")


def run_once(s: Settings, api: Api, ffmpeg: str, log, workdir: Path | None = None) -> bool:
    """Everything once. -> False when the server says the device isn't logged in anymore."""
    for step in (lambda: playlists(s, api, log), lambda: scores(s, api, log),
                 lambda: recordings(s, api, ffmpeg, log, workdir=workdir), lambda: replays(s, api, log),
                 lambda: game_settings(s, api, log), lambda: game_log(s, api, log)):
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
