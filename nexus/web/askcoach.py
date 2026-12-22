"""Practice › Ask the coach (per player): a chat with the coach about this player, with web search when it's
set up. Each user has their own chats per player (assist/chats.py): data/profiles/<pid>/stats/ask-u<uid>.json.
Answers are written in the background (a local model can take a minute); the page polls for them."""
from __future__ import annotations

import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from markupsafe import Markup, escape
from flask import abort, flash, g, jsonify, redirect, render_template, request, session, url_for

from ..assist import askcoach as ac
from ..coach.llm import ClaudeError, NoAnswer, user_error
from ..coach.ollama import OllamaError
from ..assist.chats import Chats, groups
from ..assist.coachtools import LINK, Look
from ..coach import websearch as ws
from . import coachdrafts
from .coachteam import player_tools, team_look, team_of

log = logging.getLogger(__name__)
_ex = ThreadPoolExecutor(max_workers=2, thread_name_prefix="askcoach")
_state: dict[tuple[int, int], dict] = {}            # (uid, pid) -> {"step": ..., "error": ..., "q": ...}
_lock = threading.Lock()


def register(app, store, sr, view_profile, filter_rows) -> None:
    from .aim import player_runs
    from ..stats import kovaaks as kv
    from .trainer import trainer_data

    @app.template_filter("askfmt")
    def askfmt(text, pid: int = 0) -> Markup:
        """The coach's answer as HTML: paragraphs, line breaks, **bold** and links to rounds; everything else escaped."""
        out = []
        for para in re.split(r"\n{2,}", str(text or "").strip()):
            h = str(escape(para))
            h = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", h).replace("\n", "<br>")
            h = LINK.sub((lambda x: f'<a class="rref" translate="no" href="{url_for("round_page", pid=pid, match_id=x[2], number=int(x[3]))}">{x[1]}</a>') if pid
                         else (lambda x: x[1]), h)
            out.append(f"<p>{h}</p>")
        return Markup("".join(out))

    def chats(pid: int, uid: int) -> Chats:
        return Chats(store.profile_dir(pid) / "stats" / f"ask-u{int(uid)}.json")

    @app.get("/profiles/<int:pid>/ask")
    def ask_coach(pid: int):
        p, _ = view_profile(pid)
        with _lock:
            st = dict(_state.get((g.user.id, pid)) or {})
        busy = st.get("chat") if "step" in st else None
        mine = chats(pid, g.user.id).load()
        cid = request.args.get("c") or (busy if not request.args.get("q") else None)            # 5.156.0: a new chat, unless one is asked for
        chat = next((c for c in mine if c["id"] == cid), None)
        if request.args.get("c") and chat is None:
            return redirect(url_for("ask_coach", pid=pid))                                       # deleted
        items = chat["items"] if chat else []
        return render_template("ask_coach.html", p=p, active_pid=pid, items=items, pending=st if chat and busy == cid else None,
                               chat=chat, groups=groups(mine), busy=busy, folders=sorted({c["folder"] for c in mine if c.get("folder")}),
                               letter=letter_state(pid), can_edit=_,
                               search_on=bool(ws.provider(store)), search_name=" → ".join(ws.PROVIDERS[x].split(" (")[0] for x in (ws.provider(store), ws.backup(store)) if x),
                               games=len(sr.games(pid).rows()), prefill=request.args.get("q", "")[:600])   # 4.99

    def look_for(p, rows: list[dict], search, own: bool, team=None, uid: int = 0) -> Look:
        """5.154.0: what the coach can look up for this player. own: also the report's words and the player's notes."""
        from .. import pipeline
        from ..maps import MapRegistry
        cache = store.data_dir / "cache"
        reg = MapRegistry(cache)

        def info(map_id: str, name: str):
            try:
                return reg.get(map_id, name)
            except Exception:                                # noqa: BLE001 (no map data: no callouts)
                return None

        def extra(match_id: str, number: int) -> dict:
            from .roundpage import coach_said
            with app.test_request_context():                 # it builds a link; this runs in the background
                s = coach_said(store, p.id, match_id, number)
            note = pipeline.read_notes(store.build_config(p), match_id).get(number, "")
            return {k: v for k, v in {"the_report_said": s and {"summary": s["summary"], "mistakes": s["mistakes"], "better": s["better"]},
                                      "the_players_own_note": note[:600]}.items() if v}
        look = Look(rows, cache, sr.games(p.id).load().get("puuid") or "", pipeline.load_match_from_file, info, search, extra if own else None)
        look.more = player_tools(app, store, sr, look, p, app.extensions["nexus"]["buy_marks"])
        if own:
            look.more += coachdrafts.player_drafts(look.drafts)
        if team is not None:
            tl = team_look(app, store, sr, look, team, p, info)
            look.more = tl.tools() + look.more + coachdrafts.tools(app, store, team, uid, look.drafts, tl, info)
        return look

    @app.post("/api/profiles/<int:pid>/ask")
    def ask_coach_post(pid: int):
        from .models import picked
        p, own = view_profile(pid)
        uid = g.user.id
        b = request.get_json(silent=True) or {}
        q = " ".join(str(b.get("question") or "").split())[:ac.MAX_Q]
        if not q:
            return jsonify(error="Ask a question first."), 400
        key, cs = (uid, pid), chats(pid, uid)
        with _lock:
            if "step" in (_state.get(key) or {}):
                return jsonify(error="The coach is still answering your last question."), 409
            cid = str(b.get("chat") or "")
            if cs.get(cid) is None:
                cid = cs.start(q)
            _state[key] = {"step": "Waiting for the model", "q": q, "t": time.time(), "chat": cid}
        choice = picked(store)
        search = ws.searcher(store)
        team = team_of(store, uid, pid, session.get("nav_tid"))                    # 5.157.0

        def step(text: str) -> None:
            with _lock:
                if key in _state:
                    _state[key]["step"] = text

        def typing(text: str) -> None:                   # 5.155.0: the answer so far
            with _lock:
                if key in _state:
                    _state[key]["text"] = text

        def work():
            try:
                llm, _cfg = sr._llm(p, choice)
                rows = filter_rows(sr.games(pid).rows(), "everything")
                data = ac.facts(p.riot_id, rows, player_runs(sr, pid) if kv.WEB else [], trainer_data(sr, pid))
                data.update(sr.coach_extras(pid, rows, store.data_dir / "cache"))     # 4.15
                from ..stats import utilweek
                from .utilreports import report_utilities
                ut = utilweek.coach_facts(rows, report_utilities(store, pid), p.name)  # 5.52: utility by week
                if ut:
                    data["utility"] = ut
                hist = (cs.get(cid) or {}).get("items", [])
                from ..coach.engine import playbook_for
                out = ac.answer(llm, p.name, p.language or "English", q, hist, data, search=search, step=step,
                                rows=rows, playbook=playbook_for(_cfg, hint=q),
                                look=look_for(p, rows, search, own, team, uid) if store.get("coach_tools") != "0" else None, typing=typing)
                ds = [{**d, "data": {**d["data"], "tid": team.id}} if team else d for d in out.get("drafts") or []]
                with _lock:
                    cs.add(cid, {**({"drafts": ds} if ds else {}), "q": q, "a": out["answer"], "sources": out["sources"], "searched": out["searched"],
                                 "search_errors": out["search_errors"], "picked": out.get("picked", ""), "looked": out.get("looked", []),
                                 "model": getattr(llm, "model", ""), "t": time.time()})
                    _state.pop(key, None)
            except Exception as e:                       # shown once under the question box
                log.warning("ask the coach: %s", e, exc_info=not isinstance(e, (OllamaError, ClaudeError, NoAnswer)))
                with _lock:
                    _state[key] = {"error": user_error(e), "q": q, "chat": cid}
        _ex.submit(work)
        return jsonify(ok=True, pending=True, chat=cid)

    @app.get("/api/profiles/<int:pid>/ask")
    def ask_coach_state(pid: int):
        view_profile(pid)
        key, cs = (g.user.id, pid), chats(pid, g.user.id)
        with _lock:
            st = dict(_state.get(key) or {})
            cid = request.args.get("chat") or st.get("chat") or next((c["id"] for c in cs.load()), "")          # none named: the newest
            if st.get("chat") != cid:
                st = {}
            if "error" in st:
                _state.pop(key, None)
            items = (cs.get(cid) or {}).get("items", []) if not st.get("text") else None      # still writing: only the text so far
        for it in items or []:
            if it.get("drafts"):                             # as the page shows them
                it["drafts"] = "".join(card(pid, cid, d) for d in it["drafts"])
        return jsonify(chat=cid, items=items, pending="step" in st, step=st.get("step", ""), text=st.get("text", ""),
                       error=st.get("error", ""), q=st.get("q", ""))

    # ---------------------------------------------------------------- 4.69: the weekly letter from the coach
    from ..assist import letter as lt

    def sdir(pid: int) -> Path:
        return sr.games(pid).path.parent

    def write_letter(p, choice=None, notify: bool = False, now: float | None = None) -> None:
        """In the background: this week's letter for one player (and a push to its owner when notify)."""
        key = ("letter", p.id)
        with _lock:
            if "step" in (_state.get(key) or {}):
                return
            _state[key] = {"step": "Writing", "t": time.time()}

        def work():
            from ..stats import drills as dr
            try:
                llm, _cfg = sr._llm(p, choice if choice is not None else sr.AUTO)   # Monday: the automatic-jobs model
                rows = filter_rows(sr.games(p.id).rows(), "everything")
                from ..stats import drillgoals as dg
                runs_ = dr.read_runs(sdir(p.id))
                f = lt.facts(p.name, rows, runs_, now, dg.status(dg.read(sdir(p.id)), runs_, now))
                from ..coach.engine import playbook_for
                out = lt.write(llm, p.name, p.language or "English", f, playbook=playbook_for(_cfg))
                with _lock:
                    lt.save(sdir(p.id), f["week"], out, getattr(llm, "model", ""))
                    _state.pop(key, None)
                if notify and p.owner_id:
                    from . import push
                    push.send(store, p.owner_id, f"Your week from the coach ({p.name})", out["letter"][:140],
                              url=f"/profiles/{p.id}/ask#letter", tag=f"letter-{p.id}", kind="letter")
            except Exception as e:
                log.warning("weekly letter: %s", e, exc_info=not isinstance(e, (OllamaError, ClaudeError, NoAnswer)))
                with _lock:
                    _state[key] = {"error": user_error(e)}
        _ex.submit(work)

    def letter_state(pid: int) -> dict:
        with _lock:
            st = dict(_state.get(("letter", pid)) or {})
            if "error" in st:
                _state.pop(("letter", pid), None)
        cur = lt.latest(sdir(pid))
        d = lt.read(sdir(pid))
        return {"week": cur[0] if cur else "", "letter": cur[1] if cur else None, "auto": bool(d.get("auto")),
                "this_week": lt.week_of(time.time()), "pending": "step" in st, "error": st.get("error", "")}

    @app.post("/profiles/<int:pid>/letter")
    def coach_letter(pid: int):
        p, can_edit = view_profile(pid)
        if not can_edit:
            abort(403)
        f = request.form
        if "auto" in f:
            lt.set_auto(sdir(pid), f.get("auto") == "1")
            flash("Saved: " + ("the coach writes your letter every Monday morning." if f.get("auto") == "1"
                               else "no weekly letter by itself; write it when you want."), "ok")
        else:
            from .models import picked
            write_letter(p, picked(store))
        return redirect(url_for("ask_coach", pid=pid) + "#letter")

    def tick_letters(now=None) -> list[int]:
        """4.69: Mondays from 07:00: this week's letter for every player who asked for it every week."""
        import datetime as _dt
        now = now or _dt.datetime.now()
        if now.weekday() != 0 or now.hour < 7:
            return []
        wk = lt.week_of(now.timestamp())
        done = []
        for u in store.users():
            for p in store.profiles(u.id):
                d = lt.read(sdir(p.id))
                if d.get("auto") and wk not in (d.get("weeks") or {}) and d.get("tried") != wk:
                    d["tried"] = wk
                    lt._write(sdir(p.id), d)
                    write_letter(p, notify=True, now=now.timestamp())
                    done.append(p.id)
        return done

    app.extensions["nexus"].setdefault("ticks", []).append(tick_letters)

    def card(pid: int, cid: str, d: dict, error: str = "") -> str:
        return render_template("_draft.html", d=d, p=store.profile(pid), cid=cid, error=error)

    @app.post("/profiles/<int:pid>/ask/draft/<cid>/<did>")
    def ask_coach_draft(pid: int, cid: str, did: str):
        """5.158.0: save a draft of the coach, or discard it."""
        view_profile(pid)
        cs, act, error = chats(pid, g.user.id), request.form.get("act"), ""
        with _lock:
            d = cs.draft(cid, did)
            if d is None or act not in ("save", "drop"):
                abort(404)
            if d["status"] == "open":                        # pressed twice: saved once
                url = ""
                if act == "save":
                    url, error = coachdrafts.save(app, store, g.user.id, d, pid)
                if not error:
                    d = cs.mark_draft(cid, did, "saved" if act == "save" else "dropped", url)
        if request.headers.get("X-Requested-With") == "fetch":
            return jsonify(html=card(pid, cid, d, error)), 409 if error else 200
        if error:
            flash(error, "error")
        return redirect(url_for("ask_coach", pid=pid, c=cid))

    @app.post("/profiles/<int:pid>/ask/chat/<cid>")
    def ask_coach_chat(pid: int, cid: str):
        """5.156.0: rename a chat, put it into a folder, or delete it."""
        view_profile(pid)
        f, cs = request.form, chats(pid, g.user.id)
        with _lock:
            if f.get("act") == "delete":
                ok = cs.delete(cid)
            else:
                ok = cs.change(cid, title=f.get("title"), folder=f.get("folder"))
        if not ok:
            abort(404)
        here = f.get("open", "")
        return redirect(url_for("ask_coach", pid=pid, c=here if here and (here != cid or f.get("act") != "delete") else None))
