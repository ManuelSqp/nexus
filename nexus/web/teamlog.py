"""5.48: the team's history (Team › History): who changed the strat book, the playbook, the roster, the roles, the
settings or who can see the team, and when. Roster changes are found by the store itself (update_team compares the
member lists, whoever changes them: a teammate, the Premier sync at night, the Discord bot); the rest is written here
after each change that went through (a POST to one of ENDPOINTS that didn't end in an error)."""
from __future__ import annotations

from flask import g, has_request_context, render_template, request, session, url_for

# endpoint -> (kind, what)
ENDPOINTS = {
    "team_strats": ("strats", "New strat"),
    "strat_save": ("strats", "Strat edited"),
    "strat_meta": ("strats", "Strat renamed or moved"),
    "strat_style": ("strats", "Strat style changed"),
    "strat_from_replay": ("strats", "Strat made from a replay"),
    "strat_restore": ("strats", "Older version of a strat restored"),
    "strat_delete": ("strats", "Strat deleted"),
    "strat_copy": ("strats", "Strat copied"),
    "strat_week": ("strats", "Strats of the week changed"),
    "strat_prepared": ("strats", "Prepared strats changed"),
    "strat_retakes": ("strats", "Retake plans changed"),
    "team_playbook": ("playbook", "Playbook changed"),
    "team_playbook_restore": ("playbook", "Older version of the playbook restored"),
    "team_roles_page": ("roster", "Roles changed"),
    "team_settings": ("settings", "Team settings changed"),
    "team_access_edit": ("settings", "Who can see the team changed"),
}
KINDS = {"strats": "Strat book", "playbook": "Playbook", "roster": "Roster and roles", "settings": "Settings and access"}


def _errors() -> int:
    return sum(1 for c, _m in session.get("_flashes", []) if c == "error")


def register(app, store, get_team) -> None:
    store.actor = lambda: (g.user.id if has_request_context() and getattr(g, "user", None) is not None else None)

    @app.before_request
    def team_log_before():
        if request.method != "POST" or request.endpoint not in ENDPOINTS or not request.view_args:
            return None
        tid = request.view_args.get("tid")
        if not isinstance(tid, int):
            return None
        kind, what = ENDPOINTS[request.endpoint]
        detail, url, smap = "", "", None
        sid = request.view_args.get("sid")
        if isinstance(sid, int) and kind == "strats":       # the strat's name, before a delete takes it
            s = store.strat(sid)
            if s and s.get("team_id") == tid:
                detail = " · ".join(x for x in (s.get("name") or "", s.get("map") or "", s.get("side") or "") if x)
                smap = s.get("map")
                if request.endpoint != "strat_delete":      # 5.51: to the strat with its versions open
                    url = url_for("strat_edit", tid=tid, sid=sid) + "?hist=1"
        elif kind == "playbook":
            url = url_for("team_playbook", tid=tid) + "#versions"
        elif request.endpoint == "team_strats":
            detail = " · ".join(x for x in ((request.form.get("name") or "").strip()[:80], request.form.get("map") or "",
                                            request.form.get("side") or "") if x)
        g.team_log = (tid, kind, what, detail, _errors(), url, sid if isinstance(sid, int) else None, smap)
        return None

    @app.after_request
    def team_log_after(resp):
        x = getattr(g, "team_log", None)
        if x is None or resp.status_code >= 400 or getattr(g, "user", None) is None:
            return resp
        tid, kind, what, detail, errs, url, sid, smap = x
        if _errors() > errs:                                # the form said no (a flash with an error)
            return resp
        try:
            store.add_team_log(tid, g.user.id, kind, what, detail, url)
            if kind == "strats" and sid and smap:
                strat_notice(tid, sid, smap, what, detail)
        except Exception:                                   # noqa: BLE001 (the history never breaks a change)
            pass
        return resp

    def strat_notice(tid: int, sid: int, smap: str, what: str, detail: str) -> int:
        """5.51: a push to the teammates when a strat of this week's map changes (each one at most every 30 minutes
        per strat, so drawing doesn't send a notification per save)."""
        from . import push
        t = store.team(tid)
        wm = app.extensions["nexus"].get("week_map")
        if t is None or wm is None or (wm(t) or "").lower() != smap.lower():
            return 0
        users = {t.owner_id} | {u.id for u in store.team_access(tid)}
        users |= {m.get("user_id") for m in t.member_list if m.get("user_id")}
        who = g.user.display_name or g.user.username
        now = int(__import__("time").time())
        sent = 0
        for uid in users - {g.user.id, None}:
            key = f"stratpush:{sid}:{uid}"
            if now - int(store.get(key) or 0) < 1800:
                continue
            store.set(key, str(now))
            push.send(store, uid, f"{who}: {what}", f"{detail} (this week's map)",
                      url=f"/teams/{tid}/strats/{sid}" if what != "Strat deleted" else f"/teams/{tid}/strats",
                      tag=f"strat-{sid}", kind="strats")
            sent += 1
        return sent
    app.extensions["nexus"]["strat_notice"] = strat_notice

    @app.get("/teams/<int:tid>/history")
    def team_history(tid: int):
        t = get_team(tid)
        kind = request.args.get("kind") if request.args.get("kind") in KINDS else None
        return render_template("team_history.html", t=t, rows=store.team_log(tid, kind), kinds=KINDS, kind=kind,
                               page_title="History")
