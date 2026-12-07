"""5.15: Team › Comms review: upload a voice-chat recording of a match, transcribed on the server and lined up with
the rounds (stats/comms.py).

5.28: the match picker lists the matches of everyone in the team (each once, with who of you played it; matches two
or more of you played marked "team"), by day; picking the recording finds the matches in it (by the time in its file
name, or its length and when it was saved) and says where the picked one starts in it.

Every upload needs the box "everyone on this recording agreed" ticked: recording people without their consent is a
crime in Switzerland (Art. 179bis StGB). The audio is deleted once it's transcribed (unless *keep the audio* is
ticked); the transcript can be deleted any time. Files: data/teams/<tid>/comms/<id>.json (+ the audio while it waits)."""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
from datetime import datetime
from pathlib import Path

from flask import abort, flash, g, redirect, render_template, request, url_for

from ..safepath import valid_match_id
from ..stats import comms as cm

AUDIO = {".mp3", ".wav", ".m4a", ".ogg", ".opus", ".webm", ".flac", ".mp4", ".mkv", ".zip"}   # 5.59: .zip = a track per speaker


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

    app.extensions["nexus"]["match_and_team"] = lambda t, match_id: match_and_team(t, match_id)   # 5.43: the team report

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

    def team_matches(t, limit: int = 40) -> list[dict]:
        """5.28: everyone's matches in the team, newest first, each once: {match_id, started_at, ts, day, time, map,
        score, queue, who: [names], team: two or more of you}."""
        by: dict[str, dict] = {}
        for m in t.member_list:
            p = store.profile(m.get("pid"))
            if p is None:
                continue
            try:
                rows = sr.games(p.id).rows()
            except Exception:                               # noqa: BLE001 (no stats yet)
                continue
            for r in rows:
                mid = str(r.get("match_id") or "")
                if not valid_match_id(mid):
                    continue
                x = by.setdefault(mid, {"match_id": mid, "started_at": str(r.get("started_at") or ""), "map": r.get("map") or "",
                                        "score": r.get("score") or "", "queue": r.get("queue") or "", "who": []})
                if p.name not in x["who"]:
                    x["who"].append(p.name)
        out = sorted(by.values(), key=lambda x: x["started_at"], reverse=True)[:limit]
        for x in out:
            try:
                d = datetime.fromisoformat(x["started_at"].replace("Z", "+00:00")).astimezone()
                x.update(ts=int(d.timestamp()), day=d.strftime("%d.%m.%Y"), time=d.strftime("%H:%M"))
            except ValueError:
                x.update(ts=0, day="", time="")
            x["team"] = len(x["who"]) >= 2
        return out

    def work(tid: int, cid: str, audio: Path, keep: bool) -> None:
        d = load(tid, cid) or {}
        try:
            d["status"] = "transcribing"
            save(tid, d)
            tr = app.extensions["nexus"].get("comms_transcribe", cm.transcribe)
            if audio.suffix.lower() == ".zip":              # 5.59: one track per speaker (Craig): who said what
                tmp = cdir(tid) / f"{cid}-tracks"
                try:
                    tracks = cm.tracks_from_zip(audio, tmp)
                    d["speakers_n"] = len(tracks)
                    segs = cm.merge([(who, tr(path)) for path, who in tracks])
                finally:
                    import shutil
                    shutil.rmtree(tmp, ignore_errors=True)
            else:
                segs = tr(str(audio))
            t = store.team(tid)
            match, side = match_and_team(t, d["match_id"])
            rounds = cm.rounds_of(match, side)
            al = cm.align(segs, rounds, d["offset"])
            d.update(status="done", map=match.map_name, rounds=al, summary=cm.summary(al), segments=len(segs),
                     segs=segs[:4000], speakers=cm.speakers(al))     # 5.37: kept, to line them up again
            sug = cm.suggest_offset(segs, rounds, guess=d["offset"])
            d["suggest"] = sug if sug and sug["sure"] and abs(sug["offset"] - d["offset"]) >= 8 else None
        except Exception as e:                               # noqa: BLE001 (shown on the page)
            app.logger.exception("comms review")
            d.update(status="error", error=str(e)[:300])
        finally:
            if not keep:
                audio.unlink(missing_ok=True)
                d["audio"] = ""
            save(tid, d)
            if d.get("consent_by"):                          # 5.37: tell whoever uploaded it
                try:
                    from . import push
                    ok = d.get("status") == "done"
                    push.send(store, d["consent_by"], "Comms review ready" if ok else "Comms review failed",
                              f"{d.get('map') or 'The match'}: the transcript is lined up with the rounds." if ok
                              else (d.get("error") or "Open it to see why.")[:120],
                              url=f"/teams/{tid}/comms/{cid}", tag=f"comms-{cid}", kind="report")
                except Exception:                            # noqa: BLE001 (a notification never breaks the review)
                    app.logger.exception("comms push")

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
        recent = team_matches(t)                            # 5.28: everyone's, not only the first player's
        days: dict[str, list[dict]] = {}
        for r in recent:
            days.setdefault(r["day"], []).append(r)
        return render_template("team_comms.html", t=t, tab="comms", items=items, recent=recent, days=days,
                               trend=cm.trend(items), q=request.args.get("q", "")[:120], callouts=callouts_of(items),
                               hits=cm.search(items, request.args.get("q", "")[:120]) if request.args.get("q") else None,
                               hit_max=cm.SEARCH_MAX, watch=watch_of(t, {d.get("match_id") for d in items}))

    def search_items(t):
        """5.52: Ctrl+K finds the comms reviews, and the comms search."""
        out = [("page", f"{t.name} · search the comms", url_for("team_comms", tid=t.id) + "#comms-search", "comms")]
        for p in sorted(cdir(t.id).glob("*.json"), reverse=True)[:30] if cdir(t.id).exists() else []:
            d = load(t.id, p.stem)
            if d and d.get("status") == "done":
                out.append(("comms", f"{d.get('map', '?')} comms", url_for("team_comms_view", tid=t.id, cid=d["id"]),
                            f"{d.get('by', '')} · {t.name}"))
        return out
    app.extensions["nexus"].setdefault("search_extra", []).append(search_items)

    def watch_of(t, mids) -> dict[str, str]:
        """5.52: match id -> the 3D replay of a team member who played it (comms line -> that moment in 3D)."""
        out = {}
        want = {m for m in mids if m}
        for m in t.member_list:
            if not want - set(out):
                break
            games = (sr.games(m["pid"]).load() or {}).get("games") or {}
            for mid in want - set(out):
                if mid in games:
                    out[mid] = url_for("replay_view", pid=m["pid"], match_id=mid)
        return out

    def callouts_of(items: list[dict]) -> list[dict]:
        """5.52: the callouts said per map, and names of other maps (valorant-api.com's regions, maps.py)."""
        from ..maps import MapRegistry
        try:
            maps = MapRegistry(store.data_dir / "cache").load()
        except Exception:                                    # noqa: BLE001 (no map list: no callouts part)
            return []
        names = cm.callout_names({m.name: [c.region for c in m.callouts] for m in maps if m.callouts})
        return cm.callout_use(items, names)

    # ---------------------------------------------------------------- 5.67: the comms drill (stats/commsdrill.py)
    @app.route("/teams/<int:tid>/comms/drill", methods=["GET", "POST"])
    def team_comms_drill(tid: int):
        """Pick a match and a round, call it out loud (or type it), and see the spots you called and missed."""
        from ..maps import MapRegistry
        from ..stats import commsdrill as cdr
        t = get_team(tid)
        mid = (request.values.get("match") or "").strip().lower()
        recent = [r for r in team_matches(t, 30)]
        ctx = {"t": t, "tab": "comms", "recent": recent, "mid": "", "rounds": [], "rnd": None, "kills": [], "res": None,
               "text": "", "watch": "", "map": ""}
        if mid and valid_match_id(mid):
            try:
                match, side = match_and_team(t, mid)
            except Exception:                                # noqa: BLE001 (not loadable: back to the list)
                flash("That match couldn't be loaded.", "error")
                return redirect(url_for("team_comms_drill", tid=tid))
            names = {p.puuid: p.name for p in match.players.values()}
            ctx.update(mid=mid, map=match.map_name,
                       rounds=[{"n": r.number, "won": r.winning_team == side, "kills": len(r.kills or [])} for r in match.rounds])
            n = request.values.get("round", type=int)
            r = next((x for x in match.rounds if x.number == n), None)
            if r is not None:
                ctx["rnd"] = {"n": r.number, "won": r.winning_team == side, "side": r.side_of(side)}
                ctx["kills"] = [{"t": round(k.t_round_ms / 1000), "killer": names.get(k.killer, "?"), "victim": names.get(k.victim, "?"),
                                 "ours": k.killer_team == side, "weapon": k.weapon} for k in sorted(r.kills or [], key=lambda k: k.t_round_ms)]
                w = watch_of(t, {mid}).get(mid)
                ctx["watch"] = f"{w}?round={match.rounds.index(r)}" if w else ""
                if request.method == "POST":
                    text = (request.form.get("text") or "")[:cdr.MAX_TEXT]
                    try:
                        mi = MapRegistry(store.data_dir / "cache").get(match.map_id, match.map_name)
                    except Exception:                        # noqa: BLE001
                        mi = None
                    if mi is None or not mi.callouts:
                        flash("No callouts for this map yet: the map list couldn't be loaded.", "error")
                    else:
                        found = cdr.spots(match, r, side, mi.callout_at)
                        ctx.update(text=text, res=cdr.check(text, found, mi.callouts))
        return render_template("team_comms_drill.html", **ctx)

    @app.get("/teams/<int:tid>/comms/<cid>")
    def team_comms_view(tid: int, cid: str):
        t = get_team(tid)
        d = load(tid, cid)
        if d is None:
            abort(404)
        return render_template("team_comms_view.html", t=t, tab="comms", d=d, quiet=cm.QUIET_WORDS, tags=cm.tagged(d),
                               watch=watch_of(t, {d.get("match_id")}).get(d.get("match_id")))

    @app.post("/teams/<int:tid>/comms/<cid>/offset")
    def team_comms_offset(tid: int, cid: str):
        """5.37: line the transcript up again with another start of round 1 (typed, or the suggested one)."""
        t = get_team(tid)
        d = load(tid, cid)
        if d is None or d.get("status") != "done":
            abort(404)
        if not (g.team_owner or d.get("consent_by") == g.user.id):
            abort(403)
        off = (d.get("suggest") or {}).get("offset") if request.form.get("use") == "suggest" else _offset(request.form.get("offset", ""))
        if off is None or not d.get("segs"):
            flash("Where round 1 starts in the recording: like 2:15." if d.get("segs") else
                  "This review was made before 5.37: upload it again to line it up anew.", "error")
            return redirect(url_for("team_comms_view", tid=tid, cid=cid))
        match, side = match_and_team(t, d["match_id"])
        al = cm.align(d["segs"], cm.rounds_of(match, side), off)
        d.update(offset=off, rounds=al, summary=cm.summary(al), suggest=None, speakers=cm.speakers(al))
        save(tid, d)
        flash(f"Lined up again: round 1 at {int(off // 60)}:{int(off % 60):02d}.", "ok")
        return redirect(url_for("team_comms_view", tid=tid, cid=cid))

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
