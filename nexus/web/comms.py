"""5.15: Team › Comms review: upload a voice-chat recording of a match, transcribed on the server and lined up with
the rounds (stats/comms.py).

Every upload needs the box "everyone on this recording agreed" ticked: recording people without their consent is a
crime in Switzerland (Art. 179bis StGB). The audio is deleted once it's transcribed (unless *keep the audio* is
ticked); the transcript can be deleted any time. Files: data/teams/<tid>/comms/<id>.json (+ the audio while it waits)."""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
from pathlib import Path

from flask import abort, flash, g, redirect, render_template, request, url_for

from ..safepath import valid_match_id
from ..stats import comms as cm

AUDIO = {".mp3", ".wav", ".m4a", ".ogg", ".opus", ".webm", ".flac", ".mp4", ".mkv"}


def _offset(s: str) -> float | None:
    """"2:15", "2:15.5" or "135" (seconds) -> seconds. 5.16.4: plain string checks, no regular expression (CodeQL)."""
    s = (s or "").strip()[:12]
    if s.isdigit() and len(s) <= 5:
        return float(s)
    mins, colon, rest = s.partition(":")
    secs, dot, tenth = rest.partition(".")
    if not colon or not mins.isdigit() or len(mins) > 3 or len(secs) != 2 or not secs.isdigit() or int(secs) > 59:
        return None
    if dot and not (len(tenth) == 1 and tenth.isdigit()):
        return None
    return int(mins) * 60 + int(secs) + (int(tenth) / 10 if dot else 0)


def register(app, store, sr, get_team) -> None:
    def cdir(tid: int) -> Path:
        return sr.team_dir(tid) / "comms"

    def load(tid: int, cid: str) -> dict | None:
        if not re.fullmatch(r"[0-9a-f]{12}", cid or ""):
            return None
        try:
            return json.loads((cdir(tid) / f"{cid}.json").read_text())
        except (OSError, ValueError):
            return None

    def save(tid: int, d: dict) -> None:
        cdir(tid).mkdir(parents=True, exist_ok=True)
        tmp = cdir(tid) / f"{d['id']}.tmp"
        tmp.write_text(json.dumps(d, ensure_ascii=False))
        tmp.replace(cdir(tid) / f"{d['id']}.json")

    def match_and_team(t, match_id: str):
        from .. import pipeline
        for m in t.member_list:
            p = store.profile(m["pid"])
            if p is None:
                continue
            cfg = store.build_config(p)
            match = pipeline.load_match(cfg, match_id)
            ours = {m2.get("puuid") for m2 in t.member_list if m2.get("puuid")}
            side = next((pl.team for pl in match.players.values() if pl.puuid in ours), None)
            return match, side or match.teams[0]
        raise RuntimeError("The team has no players to load the match with.")

    def work(tid: int, cid: str, audio: Path, keep: bool) -> None:
        d = load(tid, cid) or {}
        try:
            d["status"] = "transcribing"
            save(tid, d)
            segs = app.extensions["nexus"].get("comms_transcribe", cm.transcribe)(str(audio))
            t = store.team(tid)
            match, side = match_and_team(t, d["match_id"])
            al = cm.align(segs, cm.rounds_of(match, side), d["offset"])
            d.update(status="done", map=match.map_name, rounds=al, summary=cm.summary(al), segments=len(segs))
        except Exception as e:                               # noqa: BLE001 (shown on the page)
            app.logger.exception("comms review")
            d.update(status="error", error=str(e)[:300])
        finally:
            if not keep:
                audio.unlink(missing_ok=True)
                d["audio"] = ""
            save(tid, d)

    @app.route("/teams/<int:tid>/comms", methods=["GET", "POST"])
    def team_comms(tid: int):
        t = get_team(tid)
        if request.method == "POST":
            f = request.files.get("audio")
            mid = (request.form.get("match_id_other") or request.form.get("match_id") or "").strip()
            off = _offset(request.form.get("offset", ""))
            ext = Path(f.filename or "").suffix.lower() if f else ""
            if not request.form.get("consent"):
                flash("Tick that everyone on the recording agreed to it: without that it can't be uploaded.", "error")
            elif not f or ext not in AUDIO:
                flash("Pick the recording (mp3, wav, m4a, ogg, opus, webm, flac, or a video).", "error")
            elif not valid_match_id(mid):
                flash("Pick the match (or paste its match ID).", "error")
            elif off is None:
                flash("Where round 1 starts in the recording: like 2:15.", "error")
            else:
                cid = secrets.token_hex(6)
                cdir(tid).mkdir(parents=True, exist_ok=True)
                audio = cdir(tid) / f"{cid}{ext}"
                f.save(audio)
                keep = bool(request.form.get("keep"))
                save(tid, {"id": cid, "match_id": mid, "offset": off, "by": g.user.label, "status": "queued",
                           "consent_by": g.user.id, "consent_at": time.time(), "created": time.time(),
                           "audio": audio.name if keep else ""})
                th = threading.Thread(target=work, args=(tid, cid, audio, keep), daemon=True)
                th.start()
                if app.testing:
                    th.join(30)
                flash("Uploaded. Transcribing takes a few minutes; this page shows it when it's done.", "ok")
                return redirect(url_for("team_comms_view", tid=tid, cid=cid))
            return redirect(url_for("team_comms", tid=tid))
        items = []
        for p in sorted(cdir(tid).glob("*.json"), reverse=True) if cdir(tid).exists() else []:
            d = load(tid, p.stem)
            if d:
                items.append(d)
        items.sort(key=lambda d: -(d.get("created") or 0))
        recent = []
        for m in t.member_list[:1]:
            recent = [r for r in sr.games(m["pid"]).rows()[:15]]
        return render_template("team_comms.html", t=t, tab="comms", items=items, recent=recent)

    @app.get("/teams/<int:tid>/comms/<cid>")
    def team_comms_view(tid: int, cid: str):
        t = get_team(tid)
        d = load(tid, cid)
        if d is None:
            abort(404)
        return render_template("team_comms_view.html", t=t, tab="comms", d=d, quiet=cm.QUIET_WORDS)

    @app.post("/teams/<int:tid>/comms/<cid>/delete")
    def team_comms_delete(tid: int, cid: str):
        get_team(tid, manage=True)
        d = load(tid, cid)
        if d is None:
            abort(404)
        for p in cdir(tid).glob(f"{cid}.*"):
            p.unlink(missing_ok=True)
        flash("Recording and transcript deleted.", "ok")
        return redirect(url_for("team_comms", tid=tid))
