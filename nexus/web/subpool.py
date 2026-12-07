"""5.72: the substitute pool on this server (Teams › Find a sub): players put themselves in (which of their players,
the days they can, a line); team owners see them with the roles they fit and their agents (from their games) and
ask them (a notification). Kept in data/subpool.json: {uid: {pid, days, note, at}}."""
from __future__ import annotations

import json
import threading
import time
from collections import Counter

from flask import abort, flash, g, redirect, render_template, request, url_for

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_lock = threading.Lock()


def register(app, store, sr) -> None:
    def path():
        return store.data_dir / "subpool.json"

    def load() -> dict:
        try:
            d = json.loads(path().read_text())
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def save(d: dict) -> None:
        tmp = path().with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False))
        tmp.replace(path())

    def card(uid: int, e: dict) -> dict | None:
        from ..stats.teamroles import metrics, scores
        p = store.profile(int(e.get("pid") or 0))
        u = store.user(uid)
        if p is None or u is None or u.disabled or p.owner_id != uid:
            return None
        try:
            rows = sr.games(p.id).rows()
        except Exception:                                # noqa: BLE001
            rows = []
        fit = sorted(((r, v["score"]) for r, v in scores(metrics(rows)).items() if v.get("score") is not None), key=lambda x: -x[1])[:2]
        agents = [a for a, _ in Counter(r.get("agent") for r in rows if r.get("agent")).most_common(3)]
        return {"uid": uid, "name": f"{p.name}#{p.tag}", "fit": fit, "agents": agents, "games": len(rows),
                "days": [d for d in e.get("days") or [] if d in DAYS], "note": e.get("note", "")}

    def my_teams():
        return [t for t in store.teams_for_user(g.user.id) if store.team_role(t.id, g.user.id) in ("owner", "manager")]

    @app.route("/subs", methods=["GET", "POST"])
    def sub_pool():
        if request.method == "POST":
            act = request.form.get("act")
            with _lock:
                d = load()
                if act == "join":
                    try:
                        pid = int(request.form.get("pid", ""))
                    except ValueError:
                        abort(400)
                    p = store.profile(pid)
                    if p is None or p.owner_id != g.user.id:
                        abort(403)
                    d[str(g.user.id)] = {"pid": pid, "days": [x for x in request.form.getlist("days") if x in DAYS],
                                         "note": request.form.get("note", "").strip()[:200], "at": time.time()}
                    flash("You're in the pool: team owners on this server can ask you.", "ok")
                elif act == "leave":
                    d.pop(str(g.user.id), None)
                    flash("You're out of the pool.", "ok")
                elif act == "ask":
                    from . import push
                    try:
                        uid, tid = int(request.form.get("uid", "")), int(request.form.get("tid", ""))
                    except ValueError:
                        abort(400)
                    t = next((t for t in my_teams() if t.id == tid), None)
                    if t is None or str(uid) not in d or uid == g.user.id:
                        abort(400)
                    msg = request.form.get("msg", "").strip()[:200]
                    push.send(store, uid, f"{t.name} asks you to sub", msg or f"From {g.user.label}. Answer them on Discord or in Nexus.",
                              url=url_for("sub_pool"), tag=f"sub-{tid}", kind="scrims")
                    flash("Asked: they get a notification.", "ok")
                else:
                    abort(400)
                save(d)
            return redirect(url_for("sub_pool"))
        d = load()
        cards = [c for uid, e in d.items() if uid.isdigit() and (c := card(int(uid), e))]
        return render_template("sub_pool.html", cards=cards, mine=d.get(str(g.user.id)), players=store.profiles(g.user.id),
                               teams=my_teams(), days=DAYS, page_title="Find a sub")
