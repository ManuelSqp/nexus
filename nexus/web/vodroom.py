"""Team › Practice › Review room (5.119): watch one recording together, in sync, and draw on it.

Anyone in the room plays, pauses or seeks, and everyone else's video follows (each page asks the server about
every 1.5 s; whoever is "following" jumps when the shared position is more than a second off). Pause, draw on the
frame (arrows, circles, lines) and save it as a comment at that moment, or write a comment. Click a comment and
the whole room jumps there with the drawing. The team owner or a manager sends a comment to the team playbook,
under `review_notes:`, which the coach reads with the rest of the playbook.

The video is a report's recording (a job of one of the team's players). Files: data/teams/<tid>/rooms/<id>.json.
"""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
from pathlib import Path

from flask import abort, flash, g, jsonify, redirect, render_template, request, send_file, url_for

from .. import atomic

RID_RE = re.compile(r"[0-9a-f]{10}")
MAX_ROOMS = 40
MAX_COMMENTS = 300
MAX_TEXT = 300
MAX_STROKES = 30
MAX_POINTS = 600
PRESENT_S = 15
COLOURS = ("#ff4655", "#35d0a0", "#f4b740", "#5aa9ff", "#ffffff")
_lock = threading.RLock()


def clock(t: float) -> str:
    t = max(0, int(t))
    return f"{t // 3600}:{t // 60 % 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def clean_strokes(raw) -> list:
    """Drawn lines as [{c: colour, p: [[x, y], ...]}] with x, y in 0..1 (of the frame); anything else is dropped."""
    out = []
    for s in (raw if isinstance(raw, list) else [])[:MAX_STROKES]:
        if not isinstance(s, dict):
            continue
        pts = []
        for p in (s.get("p") if isinstance(s.get("p"), list) else [])[:MAX_POINTS]:
            try:
                x, y = float(p[0]), float(p[1])
            except (TypeError, ValueError, IndexError):
                continue
            if 0 <= x <= 1 and 0 <= y <= 1:
                pts.append([round(x, 4), round(y, 4)])
        if len(pts) >= 2:
            out.append({"c": s.get("c") if s.get("c") in COLOURS else COLOURS[0], "p": pts,
                        "k": "arrow" if s.get("k") == "arrow" else "line"})
    return out


def playbook_with_note(text: str, note: str) -> str:
    """The playbook with one more line under the top-level `review_notes:` list (made at the end if missing).
    Text-level, so the team's comments and layout stay as they are. Raises ValueError if it doesn't come out right."""
    import yaml
    item = "  - " + json.dumps(note, ensure_ascii=False)
    lines = text.rstrip("\n").split("\n") if text.strip() else []
    at = next((i for i, ln in enumerate(lines) if re.match(r"review_notes\s*:", ln)), None)
    if at is not None and not re.match(r"review_notes\s*:\s*(#.*)?$", lines[at]):
        raise ValueError("review_notes isn't a list in the playbook")
    if at is None:
        lines += ["", "# Notes from the review room (Team › Practice › Review room)", "review_notes:", item]
    else:
        end = at + 1
        while end < len(lines) and (lines[end].startswith((" ", "\t")) or not lines[end].strip()):
            end += 1
        while end > at + 1 and not lines[end - 1].strip():
            end -= 1
        lines.insert(end, item)
    out = "\n".join(lines) + "\n"
    try:
        doc = yaml.safe_load(out)
    except yaml.YAMLError as e:                     # the playbook itself isn't valid YAML
        raise ValueError("the playbook isn't valid YAML") from e
    if not isinstance(doc, dict) or not isinstance(doc.get("review_notes"), list) or note not in doc["review_notes"]:
        raise ValueError("review_notes isn't a list in the playbook")
    return out


def register(app, store, get_team) -> None:
    def rdir(tid: int) -> Path:
        return store.data_dir / "teams" / str(int(tid)) / "rooms"

    def load(tid: int, rid: str) -> dict:
        if not RID_RE.fullmatch(rid or ""):
            abort(404)
        try:
            return json.loads((rdir(tid) / f"{rid}.json").read_text())
        except (OSError, ValueError):
            abort(404)

    def save(tid: int, room: dict) -> None:
        d = rdir(tid)
        d.mkdir(parents=True, exist_ok=True)
        atomic.write_json(d / f"{room['id']}.json", room, ensure_ascii=False)

    def rooms(tid: int) -> list[dict]:
        out = []
        for f in rdir(tid).glob("*.json") if rdir(tid).exists() else []:
            try:
                out.append(json.loads(f.read_text()))
            except (OSError, ValueError):
                continue
        return sorted(out, key=lambda r: r.get("created", 0), reverse=True)

    def member_pids(t) -> set[int]:
        return {m["pid"] for m in t.member_list}

    def videos(t, limit: int = 30) -> list[dict]:
        """Reports of the team's players that still have their recording, newest first."""
        out = []
        for pid in member_pids(t):
            p = store.profile(pid)
            if p is None:
                continue
            for j in store.jobs(pid, limit=40):
                if j.status == "done" and j.vod_path and store.resolve(j.vod_path) is not None:
                    out.append({"job": j.id, "who": p.name, "map": j.map, "score": j.score,
                                "at": j.started_at_match or j.created_at})
        return sorted(out, key=lambda v: v["at"] or "", reverse=True)[:limit]

    def job_of(t, room: dict):
        j = store.job(room.get("job", ""))
        if j is None or j.profile_id not in member_pids(t):
            abort(404)
        return j

    def me() -> str:
        return g.user.display_name or g.user.username

    def view(room: dict) -> dict:
        now = time.time()
        here = sorted(n for u, (n, at) in (room.get("seen") or {}).items() if now - at < PRESENT_S)
        return {"state": room["state"], "comments": room["comments"], "now": now, "here": here}

    @app.route("/teams/<int:tid>/review-room", methods=["GET", "POST"])
    def team_vodroom(tid: int):
        t = get_team(tid)
        if request.method == "POST":
            jid = request.form.get("job", "")
            v = next((x for x in videos(t, 200) if x["job"] == jid), None)
            if v is None:
                abort(404)
            room = {"id": secrets.token_hex(5), "job": jid, "map": v["map"], "score": v["score"], "who": v["who"],
                    "by": me(), "by_id": g.user.id, "created": time.time(), "comments": [], "seen": {},
                    "state": {"playing": False, "t": 0.0, "at": time.time(), "by": me(), "rev": 1}}
            with _lock:
                save(tid, room)
                for old in rooms(tid)[MAX_ROOMS:]:
                    (rdir(tid) / f"{old['id']}.json").unlink(missing_ok=True)
            return redirect(url_for("team_vodroom_room", tid=tid, rid=room["id"]))
        return render_template("team_vodroom.html", t=t, tab="vodroom", page_title="Review room", rooms=rooms(tid)[:20], videos=videos(t), clock=clock)

    @app.get("/teams/<int:tid>/review-room/<rid>")
    def team_vodroom_room(tid: int, rid: str):
        t = get_team(tid)
        room = load(tid, rid)
        job_of(t, room)
        boot = {"api": url_for("team_vodroom_api", tid=tid, rid=rid), "uid": g.user.id, "me": me(),
                "colours": list(COLOURS), "can_edit": store.team_role(tid, g.user.id) != "spectator",
                "can_playbook": store.team_role(tid, g.user.id) in ("owner", "manager"), **view(room)}
        return render_template("team_vodroom_room.html", t=t, tab="vodroom", page_title="Review room", room=room, clock=clock,
                               vod=url_for("team_vodroom_vod", tid=tid, rid=rid),
                               boot=json.dumps(boot, ensure_ascii=False).replace("</", "<\\/"))

    @app.get("/teams/<int:tid>/review-room/<rid>/vod")
    def team_vodroom_vod(tid: int, rid: str):
        t = get_team(tid)
        j = job_of(t, load(tid, rid))
        path = store.resolve(j.vod_path)
        if path is None:
            abort(404)
        return send_file(path, conditional=True)

    @app.route("/teams/<int:tid>/review-room/<rid>/api", methods=["GET", "POST"])
    def team_vodroom_api(tid: int, rid: str):
        """GET: the shared position, the comments and who's here. POST {do: state|comment|delete|playbook, ...}."""
        get_team(tid)
        with _lock:
            room = load(tid, rid)
            if request.method == "GET":
                room.setdefault("seen", {})[str(g.user.id)] = [me(), time.time()]
                save(tid, room)
                return jsonify(view(room))
            b = request.get_json(silent=True) or {}
            do = b.get("do")
            if do == "state":
                try:
                    pos = max(0.0, float(b.get("t", 0)))
                except (TypeError, ValueError):
                    abort(400)
                s = room["state"]
                room["state"] = {"playing": bool(b.get("playing")), "t": round(pos, 2), "at": time.time(), "by": me(),
                                 "rev": int(s.get("rev", 0)) + 1}
            elif do == "comment":
                text = str(b.get("text") or "").strip()[:MAX_TEXT]
                strokes = clean_strokes(b.get("strokes"))
                if not text and not strokes:
                    return jsonify(error="Write something or draw first."), 400
                try:
                    pos = max(0.0, float(b.get("t", 0)))
                except (TypeError, ValueError):
                    abort(400)
                if len(room["comments"]) >= MAX_COMMENTS:
                    return jsonify(error="This room is full: start a new one."), 400
                room["comments"].append({"id": secrets.token_hex(4), "t": round(pos, 2), "text": text, "strokes": strokes,
                                         "by": me(), "by_id": g.user.id, "at": time.time()})
                room["comments"].sort(key=lambda c: c["t"])
            elif do == "delete":
                c = next((c for c in room["comments"] if c["id"] == b.get("id")), None)
                if c is None:
                    abort(404)
                if c["by_id"] != g.user.id and store.team_role(tid, g.user.id) not in ("owner", "manager"):
                    abort(403)
                room["comments"].remove(c)
            elif do == "playbook":
                if store.team_role(tid, g.user.id) not in ("owner", "manager"):
                    abort(403)
                c = next((c for c in room["comments"] if c["id"] == b.get("id")), None)
                if c is None or not c["text"]:
                    return jsonify(error="Only a comment with text can go to the playbook."), 400
                note = f"{room.get('map') or 'Match'} review ({clock(c['t'])} in {room.get('who')}'s recording): {c['text']}"
                try:
                    text = playbook_with_note(store.team_playbook(tid), note)
                except ValueError:
                    return jsonify(error="The playbook can't take the note as it is (not valid YAML, or review_notes "
                                         "isn't a list): open the Playbook page, it shows why."), 400
                from .teamplaybook import playbook_error
                if playbook_error(text):                   # the details (a YAML parser message) stay on the Playbook page
                    return jsonify(error="The playbook can't take the note as it is: open the Playbook page, it shows why."), 400
                store.set_team_playbook(tid, text)
                c["playbook"] = True
                try:
                    store.add_team_log(tid, g.user.id, "playbook", "Review note added to the playbook", c["text"][:120])
                except Exception:                              # noqa: BLE001 (the log is a nice-to-have)
                    pass
            else:
                abort(400)
            save(tid, room)
            return jsonify(view(room))

    @app.post("/teams/<int:tid>/review-room/<rid>/delete")
    def team_vodroom_delete(tid: int, rid: str):
        get_team(tid)
        room = load(tid, rid)
        if room.get("by_id") != g.user.id and store.team_role(tid, g.user.id) not in ("owner", "manager"):
            abort(403)
        (rdir(tid) / f"{rid}.json").unlink(missing_ok=True)
        flash("Room deleted.", "ok")
        return redirect(url_for("team_vodroom", tid=tid))
