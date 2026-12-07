"""5.71: the scrim finder on this server (stats/scrimboard.py)."""
from __future__ import annotations

import json
import secrets
import threading
import time
from datetime import date

from flask import abort, flash, g, redirect, render_template, request, url_for

from ..stats import scrimboard as sb

_lock = threading.Lock()


def register(app, store, get_team, known_maps) -> None:
    def path():
        return store.data_dir / "scrimboard.json"

    def load() -> list[dict]:
        try:
            d = json.loads(path().read_text())
            return d.get("posts") or [] if isinstance(d, dict) else []
        except (OSError, ValueError):
            return []

    def save(posts: list[dict]) -> None:
        p = path()
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"posts": posts}, ensure_ascii=False))
        tmp.replace(p)

    def my_teams() -> dict[int, object]:
        return {t.id: t for t in store.teams_for_user(g.user.id) if store.team_role(t.id, g.user.id) in ("owner", "manager")}

    def tell(tid: int, title: str, body: str) -> None:
        from . import push
        t = store.team(tid)
        if t is not None:
            push.send(store, t.owner_id, title, body, url="/scrims", tag=f"scrim-{tid}", kind="scrims")

    def add_event(tid: int, post: dict, other: str) -> None:
        t = store.team(tid)
        if t is None:
            return
        info = t.sync_info
        evs = list(info.get("events") or [])
        evs.append({"id": secrets.token_hex(4), "date": post["date"], "time": post["time"], "kind": "scrim",
                    "title": f"vs {other}"[:60], "map": "", "minutes": 120, "by": post["by"]})
        info["events"] = evs
        store.update_team(tid, sync=info)

    @app.route("/scrims", methods=["GET", "POST"])
    def scrim_board():
        mine = my_teams()
        today = date.today()
        if request.method == "POST":
            act = request.form.get("act")
            with _lock:
                posts = sb.prune(load(), today)
                if act == "post":
                    try:
                        tid = int(request.form.get("tid", ""))
                    except ValueError:
                        abort(400)
                    if tid not in mine:
                        abort(403)
                    p = sb.clean(request.form, list(known_maps), today)
                    if p is None:
                        flash("That needs a day in the next 60 days and a time like 19:30.", "error")
                    elif sum(1 for x in sb.open_posts(posts, today) if x["tid"] == tid) >= sb.MAX_OPEN_PER_TEAM:
                        flash("5 open posts per team at most.", "error")
                    else:
                        posts.append({**p, "id": secrets.token_hex(5), "tid": tid, "team": mine[tid].name, "by": g.user.id,
                                      "at": time.time(), "asks": []})
                        flash("Posted: teams on this server can ask for it now.", "ok")
                else:
                    post = next((x for x in posts if x["id"] == request.form.get("id")), None)
                    if post is None:
                        abort(404)
                    if act == "ask":
                        try:
                            tid = int(request.form.get("tid", ""))
                        except ValueError:
                            abort(400)
                        if tid not in mine:
                            abort(403)
                        if sb.ask(post, tid, mine[tid].name, g.user.id, request.form.get("msg", "")):
                            tell(post["tid"], f"Scrim request from {mine[tid].name}", f"For {post['date']} {post['time']}.")
                            flash("Asked: they get a notification.", "ok")
                    elif act == "accept":
                        if post["tid"] not in mine:
                            abort(403)
                        a = sb.accept(post, int(request.form.get("tid", "0") or 0))
                        if a is None:
                            abort(400)
                        add_event(post["tid"], post, a["team"])
                        add_event(a["tid"], post, post["team"])
                        tell(a["tid"], f"Scrim with {post['team']} is on", f"{post['date']} {post['time']}: it's in your events.")
                        flash(f"Scrim with {a['team']} is on: it's in both teams' events.", "ok")
                    elif act == "remove":
                        if post["tid"] not in mine:
                            abort(403)
                        posts.remove(post)
                    else:
                        abort(400)
                save(posts)
            return redirect(url_for("scrim_board"))
        posts = sb.prune(load(), today)
        return render_template("scrim_board.html", open=sb.open_posts(posts, today), mine=mine,
                               booked=[p for p in posts if p.get("with") and (p["tid"] in mine or p["with"]["tid"] in mine)],
                               maps=list(known_maps), today=today.isoformat(), page_title="Find a scrim")
