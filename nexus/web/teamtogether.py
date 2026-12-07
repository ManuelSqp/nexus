"""5.68: the team together: a welcome tour for new players (stats/teamwelcome.py), the private goal pool
(stats/goalpool.py) and shared notes per opponent (stats/oppnotes.py). Files under data/teams/<tid>/."""
from __future__ import annotations

import json
import secrets
import threading
import time
from pathlib import Path

from flask import abort, flash, g, redirect, render_template, request, url_for

from ..stats import goalpool as gp
from ..stats import oppnotes as on
from ..stats import teamwelcome as tw

_lock = threading.Lock()


def _read(p: Path, default):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def _write(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(p)


def register(app, store, sr, get_team) -> None:
    ext = app.extensions["nexus"]

    def tdir(tid: int) -> Path:
        return sr.team_dir(tid)

    def me_label() -> str:
        return g.user.display_name or g.user.username

    # ------------------------------------------------------------------ the welcome tour (35)
    def welcome_ctx(t, uid: int) -> dict:
        ticks = _read(tdir(t.id) / "welcome.json", {})
        strats = [s for s in store.strats(t.id) if not t.map_list or s.get("map") in t.map_list][:tw.MAX_STRATS]
        steps = tw.steps(list(t.map_list), strats)
        return {"steps": steps, "done": set(ticks.get(str(uid)) or []), "ticks": ticks}

    @app.route("/teams/<int:tid>/welcome", methods=["GET", "POST"])
    def team_welcome(tid: int):
        t = get_team(tid)
        if request.method == "POST":
            sid = request.form.get("step", "")
            with _lock:
                c = welcome_ctx(t, g.user.id)
                ids = {s["id"] for s in c["steps"]}
                if sid not in ids:
                    abort(400)
                mine = set(c["ticks"].get(str(g.user.id)) or [])
                if not tw.open_step(c["steps"], mine, sid):
                    flash("Do the tour first: it shows you where everything is.", "error")
                    return redirect(url_for("team_welcome", tid=tid))
                mine ^= {sid}
                c["ticks"][str(g.user.id)] = sorted(mine & ids)
                _write(tdir(tid) / "welcome.json", c["ticks"])
            return redirect(url_for("team_welcome", tid=tid) + f"#{sid}")
        c = welcome_ctx(t, g.user.id)
        prog = tw.progress(c["steps"], c["done"])
        everyone = []
        if g.team_owner:                                  # the owner sees how far each one is
            for uid, ids in c["ticks"].items():
                u = store.user(int(uid)) if uid.isdigit() else None
                if u:
                    everyone.append({"name": u.display_name or u.username, **tw.progress(c["steps"], set(ids))})
        pid = next((p.id for p in store.profiles(g.user.id)), None)
        return render_template("team_welcome.html", t=t, tab="welcome", steps=c["steps"], done=c["done"], prog=prog,
                               everyone=everyone, pid=pid, page_title="Welcome to the team",
                               tour_done=tw.tour_done(c["steps"], c["done"]))

    # ------------------------------------------------------------------ the goal pool (39)
    def goals_file(tid: int) -> Path:
        return tdir(tid) / "goals.json"

    @app.route("/teams/<int:tid>/goals", methods=["GET", "POST"])
    def team_goals(tid: int):
        t = get_team(tid)
        if request.method == "POST":
            act = request.form.get("act", "add")
            with _lock:
                items = _read(goals_file(tid), [])
                if act == "add":
                    text = gp.clean(request.form.get("text", ""))
                    kind = request.form.get("kind") if request.form.get("kind") in gp.KINDS else "team"
                    if not text:
                        flash("Write the goal first.", "error")
                    elif len(gp.mine(items, g.user.id)) >= gp.MAX_PER_USER:
                        flash("15 goals at most: tick or remove an old one.", "error")
                    else:
                        items.append({"id": secrets.token_hex(4), "uid": g.user.id, "text": text, "kind": kind,
                                      "done": False, "at": time.time()})
                        flash("Added to the pool. Nobody sees that it's yours.", "ok")
                else:
                    it = next((x for x in items if x.get("id") == request.form.get("id") and x.get("uid") == g.user.id), None)
                    if it is None:
                        abort(404)
                    if act == "done":
                        it["done"] = not it.get("done")
                    elif act == "remove":
                        items.remove(it)
                    else:
                        abort(400)
                _write(goals_file(tid), items)
            return redirect(url_for("team_goals", tid=tid))
        items = _read(goals_file(tid), [])
        return render_template("team_goals.html", t=t, tab="goals", pool=gp.pool(items), mine=gp.mine(items, g.user.id),
                               writers=len({x.get("uid") for x in items}), page_title="Goals")

    # ------------------------------------------------------------------ notes per opponent (32)
    def notes_file(tid: int) -> Path:
        return tdir(tid) / "opponent_notes.json"

    def opp_notes(tid: int, team_id: str) -> list[dict]:
        return _read(notes_file(tid), {}).get(team_id) or []
    ext["opp_notes"] = opp_notes

    @app.post("/teams/<int:tid>/premier/team/<team_id>/notes")
    def team_opp_notes(tid: int, team_id: str):
        get_team(tid)
        if not on.TEAM_ID.match(team_id):
            abort(404)
        act = request.form.get("act", "add")
        with _lock:
            data = _read(notes_file(tid), {})
            notes = data.setdefault(team_id, [])
            if act == "add":
                if not on.add(notes, secrets.token_hex(5), g.user.id, me_label(), request.form.get("text", ""), time.time(),
                              request.form.get("parent") or None):
                    flash("Write the note first.", "error")
            elif act == "remove":
                if not on.remove(notes, request.form.get("id", ""), g.user.id, bool(g.team_owner)):
                    abort(404)
            else:
                abort(400)
            if not notes:
                data.pop(team_id, None)
            _write(notes_file(tid), data)
        return redirect(url_for("team_scouted", tid=tid, team_id=team_id) + "#opp-notes")
