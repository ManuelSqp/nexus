"""5.48: the team's history (Team › History): who changed the strat book, the playbook, the roster, the roles, the
settings or who can see the team, and when. Roster changes are found by the store itself (update_team compares the
member lists, whoever changes them: a teammate, the Premier sync at night, the Discord bot); the rest is written here
after each change that went through (a POST to one of ENDPOINTS that didn't end in an error)."""
from __future__ import annotations

from flask import g, has_request_context, render_template, request, session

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
        detail = ""
        sid = request.view_args.get("sid")
        if isinstance(sid, int) and kind == "strats":       # the strat's name, before a delete takes it
            s = store.strat(sid)
            if s and s.get("team_id") == tid:
                detail = " · ".join(x for x in (s.get("name") or "", s.get("map") or "", s.get("side") or "") if x)
        elif request.endpoint == "team_strats":
            detail = " · ".join(x for x in ((request.form.get("name") or "").strip()[:80], request.form.get("map") or "",
                                            request.form.get("side") or "") if x)
        g.team_log = (tid, kind, what, detail, _errors())
        return None

    @app.after_request
    def team_log_after(resp):
        x = getattr(g, "team_log", None)
        if x is None or resp.status_code >= 400 or getattr(g, "user", None) is None:
            return resp
        tid, kind, what, detail, errs = x
        if _errors() > errs:                                # the form said no (a flash with an error)
            return resp
        try:
            store.add_team_log(tid, g.user.id, kind, what, detail)
        except Exception:                                   # noqa: BLE001 (the history never breaks a change)
            pass
        return resp

    @app.get("/teams/<int:tid>/history")
    def team_history(tid: int):
        t = get_team(tid)
        kind = request.args.get("kind") if request.args.get("kind") in KINDS else None
        return render_template("team_history.html", t=t, rows=store.team_log(tid, kind), kinds=KINDS, kind=kind,
                               page_title="History")
