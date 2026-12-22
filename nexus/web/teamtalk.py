"""5.149.0: what the team has to agree on: open strat questions (stats/stratopen.py), short polls (stats/polls.py) and
(5.150.0) the rulebook (stats/teamrules.py). Files under data/teams/<tid>/: questions.json, polls.json, rules.json."""
from __future__ import annotations

import secrets
import threading
import time

from flask import abort, flash, g, redirect, render_template, request, url_for

from .. import docstore
from ..stats import polls as pl
from ..stats import stratopen as so
from ..stats import teamrules as tr

_lock = threading.Lock()


def register(app, store, sr, get_team) -> None:
    ext = app.extensions["nexus"]

    def me() -> str:
        return g.user.display_name or g.user.username

    def people(t) -> dict[int, str]:
        """Everyone with an account who can vote in this team: {user id: name}."""
        uids = [t.owner_id] + [m["user_id"] for m in t.member_list if m.get("user_id")] + list(store.team_roles(t.id))
        out = {}
        for uid in dict.fromkeys(uids):
            u = store.user(uid) if uid else None
            if u and store.team_role(t.id, uid) not in (None, "spectator"):
                out[uid] = u.display_name or u.username
        return out

    def notify(t, title: str, text: str, url: str, tag: str) -> None:
        from . import push
        for uid in people(t):
            if uid != g.user.id:
                push.send(store, uid, title, text, url=url, tag=tag, kind="polls")

    # ------------------------------------------------------------------ open strat questions
    def q_file(tid: int):
        return sr.team_dir(tid) / "questions.json"

    def q_read(tid: int) -> dict:
        d = docstore.read(q_file(tid), {}) or {}
        return {"asked": d.get("asked") or [], "skip": d.get("skip") or []}

    def comp_of(t, m: str) -> list[str]:
        """The agents of the draft marked as your comp on this map ([] without one)."""
        d = next((d for d in store.drafts(t.id, m) if (d["data"] or {}).get("status") == "main"), None)
        return [s["agent"] for s in d["data"].get("slots", []) if s.get("agent")] if d else []

    def q_view(t, m: str) -> dict:
        strats = []
        for row in store.strats(t.id):
            if row["map"] == m:
                full = store.strat(row["id"]) or {}
                strats.append({**row, "data": full.get("data") if isinstance(full.get("data"), dict) else {}})
        return so.view(strats, m, q_read(t.id), comp_of(t, m))

    def week_map(t) -> str | None:
        try:
            return ext["week_map"](t) if "week_map" in ext and t.premier_info.get("tag") else None
        except Exception:                                    # noqa: BLE001
            return None

    def open_for(t, m: str | None) -> int:
        """How many are open on a map (Home and the brief)."""
        return q_view(t, m)["open"] if m else 0
    ext["strat_questions"] = open_for
    ext["strat_questions_view"] = q_view
    ext["team_comp"] = comp_of                               # 5.157.0: for the coach's look-ups, like team_rules_of below

    def ask(d: dict, t, m: str, text: str, sid=None) -> bool:
        """An open question about a map (or one of its strats) into d. False: no text, or too many open ones."""
        s = next((s for s in store.strats(t.id) if s["id"] == sid and s["map"] == m), None)
        if not text or len([x for x in d["asked"] if not x.get("answer")]) >= so.MAX_ASKED:
            return False
        d["asked"].append({"id": secrets.token_hex(4), "map": m, "sid": s["id"] if s else None, "strat": s["name"] if s else "",
                           "text": text, "uid": g.user.id, "by": me(), "at": time.time()})
        return True

    def question_add(t, m: str, text: str, sid=None) -> str:
        """5.159.0: for the coach's drafts. -> "" or what's wrong"""
        with _lock:
            d = q_read(t.id)
            if not ask(d, t, m, " ".join(str(text).split())[:so.MAX_LEN], sid):
                return "There are too many open questions: answer some first."
            d["asked"] = d["asked"][-300:]
            docstore.write(q_file(t.id), d)
        return ""
    ext["question_add"] = question_add

    @app.route("/teams/<int:tid>/questions", methods=["GET", "POST"])
    def team_questions(tid: int):
        t = get_team(tid)
        wk = week_map(t)
        maps = list(dict.fromkeys(([wk] if wk else []) + list(t.map_list) + sorted({s["map"] for s in store.strats(tid)})))
        if request.method == "POST":
            f = request.form
            act, m = f.get("act", ""), f.get("map", "")
            if m not in maps:
                abort(400)
            text = " ".join((f.get("text") or "").split())[:so.MAX_LEN]
            with _lock:
                d = q_read(tid)
                item = next((x for x in d["asked"] if x["id"] == f.get("id")), None)
                if act == "ask":
                    if not ask(d, t, m, text, f.get("sid", type=int)):
                        flash("Write the question first.", "error")
                elif act == "answer" and item is not None and text:
                    item.update(answer=text, answered_by=me(), answered_at=time.time())
                elif act == "reopen" and item is not None:
                    for k in ("answer", "answered_by", "answered_at"):
                        item.pop(k, None)
                elif act == "remove" and item is not None and (item["uid"] == g.user.id or g.team_owner):
                    d["asked"].remove(item)
                elif act == "skip":
                    d["skip"] = list(dict.fromkeys(d["skip"] + [f.get("key", "")[:80]]))[-400:]
                elif act == "unskip":
                    keys = {x["key"] for x in so.found([], m)} | {k for k in d["skip"] if any(k.startswith(f"{s['id']}:") for s in store.strats(tid) if s["map"] == m)}
                    d["skip"] = [k for k in d["skip"] if k not in keys]
                else:
                    abort(400)
                d["asked"] = d["asked"][-300:]
                docstore.write(q_file(tid), d)
            return redirect(url_for("team_questions", tid=tid, map=m))
        m = request.args.get("map") or (maps[0] if maps else None)
        if m is not None and m not in maps:
            abort(404)
        return render_template("team_questions.html", t=t, tab="questions", maps=maps, sel=m, week=wk, v=q_view(t, m) if m else None,
                               counts={x: open_for(t, x) for x in maps}, strats=[s for s in store.strats(tid) if s["map"] == m],
                               max_len=so.MAX_LEN, page_title="Open questions")

    # ------------------------------------------------------------------ polls
    def p_file(tid: int):
        return sr.team_dir(tid) / "polls.json"

    def p_read(tid: int) -> list[dict]:
        d = docstore.read(p_file(tid), []) or []
        return d if isinstance(d, list) else []

    def open_polls(t, uid: int) -> list[dict]:
        """The open polls you haven't voted in yet (Home)."""
        if store.team_role(t.id, uid) in (None, "spectator"):
            return []
        return [pl.view(p, uid, {}) for p in p_read(t.id) if pl.is_open(p) and str(uid) not in p["votes"]]
    ext["open_polls"] = open_polls

    def poll_add(t, q: str, options: list[str], days: int = 3, secret: bool = False, discord: bool = False) -> str:
        """A new poll, and everyone hears about it. -> "" or what's wrong"""
        with _lock:
            ps = p_read(t.id)
            new = pl.make(g.user.id, me(), q, options, days, secret)
            if new is None:
                return "A poll needs a question and at least two answers."
            if sum(pl.is_open(x) for x in ps) >= pl.MAX_OPEN:
                return "Close an open poll first: more than eight at once and nobody votes."
            ps.append(new)
            docstore.write(p_file(t.id), ps[-pl.KEEP:])
        notify(t, f"{me()} asks: {new['q']}", " · ".join(new["options"]), url_for("team_polls", tid=t.id), f"poll-{new['id']}")
        if discord:
            to_discord(t, new)
        return ""
    ext["poll_add"] = poll_add                               # 5.159.0: for the coach's drafts

    @app.route("/teams/<int:tid>/polls", methods=["GET", "POST"])
    def team_polls(tid: int):
        t = get_team(tid)
        voters = people(t)
        if request.method == "POST":
            f = request.form
            act = f.get("act", "")
            if act == "new":
                if err := poll_add(t, f.get("q", ""), f.getlist("o"), f.get("days", 3, type=int), f.get("secret") == "1", f.get("discord") == "1"):
                    flash(err, "error")
                return redirect(url_for("team_polls", tid=tid))
            with _lock:
                ps = p_read(tid)
                p = next((x for x in ps if x["id"] == f.get("id")), None)
                if p is None:
                    abort(404)
                if act == "vote":
                    if not pl.vote(p, g.user.id, f.get("i", -1, type=int), len(voters)):
                        flash("That poll is closed.", "error")
                elif act in ("close", "delete") and (p["uid"] == g.user.id or g.team_owner):
                    if act == "close":
                        p["closed"] = True
                    else:
                        ps.remove(p)
                else:
                    abort(403)
                docstore.write(p_file(tid), ps)
            back = request.form.get("next")
            return redirect(url_for("index") if back == "home" else url_for("team_polls", tid=tid))
        vs = [pl.view(p, g.user.id, voters) for p in reversed(p_read(tid))]
        from ..discord import channel
        return render_template("team_polls.html", t=t, tab="polls", polls=[v for v in vs if v["open"]], old=[v for v in vs if not v["open"]][:15],
                               voters=len(voters), days=pl.DAYS, discord=bool(channel(t.discord_info, "prep")), maps=list(t.map_list)[:6], page_title="Polls")

    def to_discord(t, p: dict) -> None:
        from ..discord import DiscordError, channel, post
        url = channel(t.discord_info, "prep")
        if not url:
            return
        try:
            post(url, f"📊 **{p['q']}**\n" + "\n".join(f"{i}. {o}" for i, o in enumerate(p["options"], 1))
                 + f"\n{url_for('team_polls', tid=t.id, _external=True)}")
        except DiscordError as e:
            flash(str(e), "error")

    # ------------------------------------------------------------------ 5.150.0: the rulebook
    def r_file(tid: int):
        return sr.team_dir(tid) / "rules.json"

    def r_read(tid: int) -> list[dict]:
        d = docstore.read(r_file(tid), []) or []
        return d if isinstance(d, list) else []

    def rules_todo(t, uid: int) -> int:
        """Rules this user hasn't agreed to yet (Home)."""
        return tr.view(r_read(t.id), uid, people(t))["todo"]
    ext["rules_todo"] = rules_todo
    ext["team_rules_of"] = r_read

    def rule_add(t, cat: str, text: str) -> str:
        """A new team rule: in at once from the owner or a manager, else suggested. -> "" or what's wrong"""
        with _lock:
            rules = r_read(t.id)
            x = tr.new(cat, text, me(), g.user.id, g.team_owner)
            if x is None:
                return "Write the rule first."
            if len(rules) >= tr.MAX:
                return "Sixty rules are more than anyone remembers: remove one first."
            docstore.write(r_file(t.id), [*rules, x])
        notify(t, f"{me()} added a team rule" if x["in"] else f"{me()} suggests a team rule", x["text"], url_for("team_rules", tid=t.id), f"rule-{x['id']}")
        return ""
    ext["rule_add"] = rule_add                               # 5.159.0: for the coach's drafts

    @app.route("/teams/<int:tid>/rules", methods=["GET", "POST"])
    def team_rules(tid: int):
        t = get_team(tid)
        if request.method == "POST":
            f, uid = request.form, g.user.id
            act = f.get("act", "")
            if act == "new":
                if err := rule_add(t, f.get("cat", ""), f.get("text", "")):
                    flash(err, "error")
                return redirect(url_for("team_rules", tid=tid))
            with _lock:
                rules = r_read(tid)
                r = next((x for x in rules if x["id"] == f.get("id")), None)
                if act == "examples" and g.team_owner:
                    have = {x["text"] for x in rules}
                    rules += [x for c, text in tr.EXAMPLES if text not in have and (x := tr.new(c, text, me(), uid, False))]
                elif act == "agree_all":
                    for x in rules:
                        if x["in"] and uid not in x["ok"]:
                            x["ok"].append(uid)
                elif r is None:
                    abort(404)
                elif act == "agree":
                    r["ok"] = [u for u in r["ok"] if u != uid] if uid in r["ok"] else r["ok"] + [uid]
                elif act == "remove" and (g.team_owner or (r["uid"] == uid and not r["in"])):
                    rules.remove(r)
                elif not g.team_owner:
                    abort(403)
                elif act == "accept":
                    r["in"] = True
                elif act == "coach" and r["cat"] in tr.COACHABLE:
                    r["coach"] = not r.get("coach")
                elif act == "change":
                    tr.change(r, f.get("text", ""), uid)
                else:
                    abort(400)
                docstore.write(r_file(tid), rules[:tr.MAX])
            return redirect(url_for("team_rules", tid=tid))
        return render_template("team_rules.html", t=t, tab="rules", v=tr.view(r_read(tid), g.user.id, people(t)), cats=tr.CATS,
                               max_len=tr.MAX_LEN, everyone=len(people(t)), page_title="Team rules")
