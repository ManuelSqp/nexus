"""5.14: the public player card, the tryouts board and the season recap.

- Player card (opt-in, the player's page › *Public card*): a page with his roles, agents, maps and recent form, at
  a secret address (/c/<token>) to link in LFT posts. Only the player himself (or the profile's owner) turns it on.
- Tryouts (team › Tryouts): candidates with their Riot ID, role and notes from each trial, and every member's vote
  (yes / maybe / no). *Add as a player* makes a player profile, so Nexus loads his games like for anyone else.
- Season recap (team › Recap): a card per player and one for the team over a period (this stage by default, or
  the last 4/8 weeks), made to screenshot and post; *Post to Discord* sends the summary to the team's channel."""
from __future__ import annotations

import secrets
import time
from datetime import date, timedelta

from flask import abort, flash, g, redirect, render_template, request, url_for

from .. import docstore
from ..stats import recap


def register(app, store, sr, get_team, view_profile) -> None:
    # ------------------------------------------------------------------ the public player card
    @app.post("/profiles/<int:pid>/card")
    def player_card_toggle(pid: int):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        f = sr.games(pid).path.parent / "card.json"
        cur = docstore.read(f, {}) or {}
        if cur.get("token"):
            store.set(f"card:{cur['token']}", "")
        if request.form.get("off"):
            docstore.write(f, {})
            flash("The public card is off.", "ok")
        else:
            tok = secrets.token_urlsafe(12)
            store.set(f"card:{tok}", str(pid))
            docstore.write(f, {"token": tok, "since": time.time()})
            flash("Public card on: " + url_for("player_card", token=docstore.read(f)["token"], _external=True)
                  + (" (a new address: the old one stopped working)" if cur.get("token") else ""), "ok")
        return redirect(url_for("player_card_page", pid=pid))

    @app.get("/profiles/<int:pid>/card")
    def player_card_page(pid: int):
        p, can_edit = view_profile(pid)
        tok = (docstore.read(sr.games(pid).path.parent / "card.json", {}) or {}).get("token")
        return render_template("player_card.html", p=p, s=recap.player(sr.games(pid).rows()[:60]), owner_view=True,
                               can_edit=can_edit, url=url_for("player_card", token=tok, _external=True) if tok else "",
                               active_pid=pid)

    @app.get("/c/<token>")
    def player_card(token: str):
        pid = store.get(f"card:{token}") if len(token or "") < 40 else ""
        p = store.profile(int(pid)) if pid and pid.isdigit() else None
        if p is None:
            abort(404)
        from .linkpreview import card_text
        s = recap.player(sr.games(p.id).rows()[:60])
        return render_template("player_card_public.html", p=p, s=s, og_text=card_text(p, s))

    # ------------------------------------------------------------------ tryouts
    def tpath(tid: int):
        return sr.team_dir(tid) / "tryouts.json"

    @app.route("/teams/<int:tid>/tryouts", methods=["GET", "POST"])
    def team_tryouts(tid: int):
        t = get_team(tid)
        data = docstore.read(tpath(tid), {}) or {}
        items = data.get("items") or []
        if request.method == "POST":
            act = request.form.get("act")
            cid = request.form.get("id", "")
            c = next((x for x in items if x["id"] == cid), None)
            if act == "add":
                rid = " ".join(request.form.get("riot_id", "").split())[:40]
                if "#" not in rid:
                    flash("Riot ID as Name#TAG.", "error")
                else:
                    items.append({"id": secrets.token_hex(4), "riot_id": rid, "role": request.form.get("role", "")[:30],
                                  "added_by": g.user.id, "trials": [], "votes": {}, "status": "open"})
            elif c and act == "trial":
                note = " ".join(request.form.get("note", "").split())[:400]
                if note:
                    c["trials"].append({"by": g.user.label, "note": note, "date": date.today().isoformat()})
            elif c and act == "vote" and request.form.get("vote") in ("yes", "maybe", "no"):
                c["votes"][str(g.user.id)] = {"vote": request.form["vote"], "name": g.user.label}
            elif c and act in ("accept", "decline", "reopen"):
                get_team(tid, manage=True)
                c["status"] = {"accept": "accepted", "decline": "declined", "reopen": "open"}[act]
            elif c and act == "remove":
                get_team(tid, manage=True)
                items.remove(c)
            elif c and act == "profile":
                name, _, tag = c["riot_id"].partition("#")
                pid = store.create_profile(g.user.id, name.strip(), tag.strip())
                c["pid"] = pid
                flash(f"{c['riot_id']} is a player now: his games load like everyone's.", "ok")
            docstore.write(tpath(tid), {"items": items})
            return redirect(url_for("team_tryouts", tid=tid))
        for c in items:
            vs = [v["vote"] for v in c["votes"].values()]
            c["tally"] = {k: vs.count(k) for k in ("yes", "maybe", "no")}
            c["mine"] = (c["votes"].get(str(g.user.id)) or {}).get("vote")
            c["stats"] = recap.player(sr.games(c["pid"]).rows()[:40]) if c.get("pid") else None
        return render_template("team_tryouts.html", t=t, tab="tryouts", items=items)

    # ------------------------------------------------------------------ season recap
    def period(t) -> tuple[str, str, str]:
        weeks = request.args.get("weeks", type=int)
        if weeks in (4, 8, 12):
            return (date.today() - timedelta(weeks=weeks)).isoformat(), "", f"the last {weeks} weeks"
        stage = ((t.premier_info or {}).get("stage") or {}) if isinstance(t.premier_info, dict) else {}
        if stage.get("start"):
            return str(stage["start"])[:10], str(stage.get("end") or "")[:10], "this stage"
        return (date.today() - timedelta(weeks=8)).isoformat(), "", "the last 8 weeks"

    def cards_of(t, since: str, until: str) -> list[dict]:
        out = []
        for m in t.member_list:
            p = store.profile(m["pid"])
            if p is None or m.get("kind") not in ("starter", "sub"):
                continue
            out.append({"pid": p.id, "name": p.name, "stats": recap.player(sr.games(p.id).rows(), since, until)})
        return out

    def recap_of(t, since: str = "") -> tuple[list[dict], dict | None]:
        """5.91: for the season report: each player's numbers since `since` and the team summary."""
        cards = cards_of(t, since, "")
        return cards, recap.team(cards)
    app.extensions["nexus"]["team_recap"] = recap_of

    @app.route("/teams/<int:tid>/recap", methods=["GET", "POST"])
    def team_recap(tid: int):
        t = get_team(tid)
        since, until, label = period(t)
        cards = cards_of(t, since, until)
        summary = recap.team(cards)
        if request.method == "POST":
            get_team(tid, manage=True)
            lines = [f"🏆 **{t.name}: recap of {label}**"]
            if summary:
                lines.append(f"Most games: {summary['most_games']} · best K/D: {summary['best_kd']}"
                             + (f" · most improved: {summary['improved']}" if summary.get("improved") else ""))
            for c in cards:
                s = c["stats"]
                if s.get("games"):
                    lines.append(f"**{c['name']}** {s['agent']} · {s['games']} games · K/D {s['kd']} · ACS {s['acs']}"
                                 + (f" · best map {s['best_map']['map']} {s['best_map']['win_pct']}%" if s.get("best_map") else ""))
            text = "\n".join(lines)[:1900]
            ext = app.extensions["nexus"]
            ok = False
            if ext.get("discord_send") and ext.get("discord_ready") and ext["discord_ready"](t):
                ok = ext["discord_send"](t, text)
            elif t.discord_info.get("focus_url") or t.discord_info.get("prep_url"):
                from ..discord import post
                post(t.discord_info.get("focus_url") or t.discord_info.get("prep_url"), text)
                ok = True
            flash("Recap posted to Discord." if ok else "Set up the Discord bot or a webhook first (team ⚙ Settings).",
                  "ok" if ok else "error")
            return redirect(url_for("team_recap", tid=tid))
        return render_template("team_recap.html", t=t, tab="recap", cards=cards, summary=summary, label=label)
