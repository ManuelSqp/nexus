"""5.13: read-only share links, for a stand-in or a coach without an account.

From the strat book: *Share* on a strat, on a map (all the team's strats on it) or on the prep against an opponent
(the boards drafted "vs <team>"). The link shows the call cards: each step's call, every agent's job and the notes.
Nothing can be changed from it; the team's owner or managers see every link on the team's settings and can stop any.
"""
from __future__ import annotations

import secrets

from flask import abort, flash, g, redirect, render_template, request, url_for

from ..stats import stratbook
from .store import now

KINDS = ("strat", "map", "prep")


def create(store, kind: str, tid: int, ref: str, uid: int | None) -> str:
    token = secrets.token_urlsafe(18)
    store._exec("INSERT INTO share_links(token, kind, team_id, ref, created_by, created) VALUES(?, ?, ?, ?, ?, ?)",
                (token, kind, tid, str(ref)[:120], uid, now()))
    return token


def links(store, tid: int) -> list[dict]:
    return [dict(r) for r in store._all("SELECT * FROM share_links WHERE team_id = ? ORDER BY created DESC", (tid,))]


def strats_for(store, kind: str, tid: int, ref: str) -> list[dict]:
    if kind == "strat":
        try:
            s = store.strat(int(ref))
        except ValueError:
            return []
        return [s] if s and s["team_id"] == tid else []
    rows = store.strats(tid)
    if kind == "map":
        rows = [r for r in rows if r["map"].lower() == ref.lower()]
    else:                                                   # prep: the boards drafted against this opponent
        rows = [r for r in rows if r["name"].lower().startswith(f"vs {ref.lower()}:")]
    return [s for s in (store.strat(r["id"]) for r in rows) if s]


def register(app, store, get_team) -> None:
    @app.post("/teams/<int:tid>/share")
    def team_share(tid: int):
        t = get_team(tid, manage=True)
        kind, ref = request.form.get("kind", ""), (request.form.get("ref") or "").strip()
        if kind not in KINDS or not ref or not strats_for(store, kind, t.id, ref):
            flash("Nothing to share there.", "error")
            return redirect(url_for("team_settings", tid=tid) + "#share-links")
        token = create(store, kind, t.id, ref, g.user.id)
        flash("Share link made: " + url_for("shared_strats", token=token, _external=True), "ok")
        return redirect(url_for("team_settings", tid=tid) + "#share-links")

    @app.post("/teams/<int:tid>/share/<token>/stop")
    def team_share_stop(tid: int, token: str):
        t = get_team(tid, manage=True)
        store._exec("DELETE FROM share_links WHERE token = ? AND team_id = ?", (token, t.id))
        flash("The link doesn't work any more.", "ok")
        return redirect(url_for("team_settings", tid=tid) + "#share-links")

    @app.get("/s/<token>")
    def shared_strats(token: str):
        rows = store._all("SELECT * FROM share_links WHERE token = ?", (token,))
        if not rows:
            abort(404)
        link = dict(rows[0])
        t = store.team(link["team_id"])
        strats = strats_for(store, link["kind"], link["team_id"], link["ref"]) if t else []
        if not strats:
            abort(404)
        store._exec("UPDATE share_links SET views = views + 1 WHERE token = ?", (token,))
        cards = [dict(stratbook.card(s), map=s["map"]) for s in strats]
        title = {"strat": cards[0]["name"], "map": f"{link['ref']}: the strats", "prep": f"Prep vs {link['ref']}"}[link["kind"]]
        maps = sorted({c["map"] for c in cards})
        og_text = (f"{len(cards)} strat{'s' if len(cards) != 1 else ''} on {', '.join(maps)} from {t.name}, read only."
                   if len(cards) != 1 else f"{cards[0]['map']} · {cards[0].get('side', '')} · from {t.name}, read only.")
        return render_template("shared_strats.html", team=t, cards=cards, title=title, og_text=og_text)
