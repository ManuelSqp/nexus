"""5.30: one coaching playbook per team (Roster & setup › Team playbook).

Before, every player carried his own copy of the team's playbook (Player & playbook). Now the team has one: the coach
judges every round of every player in the team against it, with the player's own playbook on top (left out when it's
the same text, e.g. an old copy). Teammates with their own account who link themselves to a player of the team get it
for their own player with that Riot ID too. A player in several teams with a playbook: the oldest team's.

Owner and managers change it (or take a player's own as the team's to start); everyone in the team reads it. A
player's own copy can be cleared here by whoever owns that player (the own playbooks stay a feature: Player & playbook).
Stored in data/teams/<tid>/playbook.yaml (store.team_playbook)."""
from __future__ import annotations

from flask import abort, flash, g, redirect, render_template, request, url_for

MAX_LEN = 60_000


def playbook_error(text: str) -> str | None:
    """Why a playbook can't be saved (not YAML, maps not by name), or None. Shared with the player form."""
    if not text.strip():
        return None
    if len(text) > MAX_LEN:
        return f"The playbook is too long (at most {MAX_LEN} characters)."
    import yaml
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as e:
        return f"Playbook is not valid YAML: {e}"
    if isinstance(doc, dict) and doc.get("maps") and not isinstance(doc["maps"], dict):
        return "Playbook 'maps' must list each map by name, e.g. Ascent: ..."
    return None


def _same(a: str, b: str) -> bool:
    return a.strip() == b.strip()


def register(app, store, get_team, example: str) -> None:
    def players(t) -> list[dict]:
        """The team's players (its owner's) with their own playbook: none, the same as the team's, or their own."""
        team_text = store.team_playbook(t.id)
        out = []
        for m in t.member_list:
            p = store.profile(m.get("pid"))
            if p is None or p.owner_id != t.owner_id:
                continue
            own = p.playbook or ""
            used = store.playbook_team(p)
            out.append({"pid": p.id, "name": p.name, "tag": p.tag, "kind": m.get("kind", ""),
                        "own": "none" if not own.strip() else ("same" if _same(own, team_text) else "own"),
                        "mine": p.owner_id == g.user.id,
                        "other_team": used.name if used is not None and used.id != t.id else ""})
        return out

    @app.route("/teams/<int:tid>/playbook", methods=["GET", "POST"])
    def team_playbook(tid: int):
        t = get_team(tid)
        if request.method == "POST":
            what = request.form.get("what", "save")
            if what == "clear_own":                       # a player's own copy: only whoever owns that player
                pid = request.form.get("pid", "")
                p = store.profile(int(pid)) if pid.isdigit() else None
                if p is None or not any(m.get("pid") == p.id for m in t.member_list) or p.owner_id != g.user.id:
                    abort(403)
                store.update_profile(p.id, playbook="")
                flash(f"{p.name}'s own playbook is cleared: the coach uses only the team's for him now.", "ok")
                return redirect(url_for("team_playbook", tid=tid) + "#players")
            if not g.team_owner:
                abort(403)
            if what == "from":                            # start from a player's own playbook
                pid = request.form.get("pid", "")
                p = store.profile(int(pid)) if pid.isdigit() else None
                if p is None or p.owner_id != t.owner_id or not any(m.get("pid") == p.id for m in t.member_list):
                    abort(404)
                text = p.playbook or ""
            else:
                text = request.form.get("playbook", "").replace("\r\n", "\n")
            err = playbook_error(text)
            if err:
                flash(err, "error")
                return render_template("team_playbook.html", t=t, tab="playbook", text=text, players=players(t),
                                       example=example), 400
            store.set_team_playbook(tid, text)
            flash("Team playbook saved: the coach judges every player of the team against it." if text.strip()
                  else "Team playbook removed: each player's own playbook counts again.", "ok")
            return redirect(url_for("team_playbook", tid=tid))
        return render_template("team_playbook.html", t=t, tab="playbook", text=store.team_playbook(tid),
                               players=players(t), example=example, versions=versions(tid), keep=store.PLAYBOOK_VERSIONS_KEPT)

    def versions(tid: int) -> list[dict]:
        return [{**v, "text": store.playbook_version(tid, v["id"]) or ""} for v in store.playbook_versions(tid)]

    @app.post("/teams/<int:tid>/playbook/versions/<vid>/restore")
    def team_playbook_restore(tid: int, vid: str):
        """5.51: back to an earlier version (the one it replaces is kept as a version too)."""
        get_team(tid)
        if not g.team_owner:
            abort(403)
        text = store.playbook_version(tid, vid)
        if text is None:
            abort(404)
        store.set_team_playbook(tid, text)
        flash("The earlier version is the team's playbook again.", "ok")
        return redirect(url_for("team_playbook", tid=tid))
