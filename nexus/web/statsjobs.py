"""Background work for the stats pages: history imports (HenrikDev) and playstyle tips (Ollama).

Runs on its own single worker, separate from the coaching queue, so a long import never
blocks a coaching run. Status lives in memory (the results are files, so a restart only
loses the progress text)."""
from __future__ import annotations

import json
import logging
import re
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .. import pipeline
from ..stats.games import CARD_RE, GameStore, import_games
from .store import Store
from .. import atomic

log = logging.getLogger(__name__)
RETRY_DOWN_S = 30 * 60   # 5.106: HenrikDev down: the next try
FULL_LIMIT = 60          # recent full matches per queue (10 per request)
STORED_LIMIT = 300       # archive summaries per queue (20 per request)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "x"


class StatsRunner:
    def __init__(self, store: Store):
        self.store = store
        self.ex = ThreadPoolExecutor(max_workers=1, thread_name_prefix="stats")
        self._state: dict[str, dict] = {}
        self._lock = threading.Lock()
        self.last_tick = 0.0             # when the scheduler last looked at the clock (admin overview)
        self._accounts: dict[int, dict] = {}   # pid -> the account follow_rename just looked up (save_account)
        self._focus_first: set[str] = set()                 # 5.144.0: players whose first focus was worked out
        self._retries: dict[int, threading.Timer] = {}   # 5.106: pid -> the import waiting for HenrikDev to be back

    # ---- paths ------------------------------------------------------------
    def games(self, pid: int) -> GameStore:
        return GameStore(self.store.profile_dir(pid) / "stats" / "games.json")

    def rank_path(self, pid: int) -> Path:
        return self.store.profile_dir(pid) / "stats" / "rank.json"

    def tips_path(self, pid: int, map_name: str, queue: str) -> Path:
        return self.store.profile_dir(pid) / "stats" / "tips" / f"{slug(map_name)}_{queue}.json"

    def read_tips(self, pid: int, map_name: str, queue: str) -> dict | None:
        p = self.tips_path(pid, map_name, queue)
        try:
            return json.loads(p.read_text()) if p.exists() else None
        except ValueError:
            return None

    # ---- status -----------------------------------------------------------
    def status(self, key: str) -> dict | None:
        with self._lock:
            st = self._state.get(key)
            return dict(st, log=list(st["log"])) if st else None

    def busy(self, key: str) -> bool:
        st = self.status(key)
        return bool(st and st["status"] in ("queued", "running"))

    def busy_for(self, pids=(), tids=()) -> bool:
        """5.24.1: is anything queued or running for these players or teams (deleting an account waits for it)."""
        heads = {f"import:{int(p)}" for p in pids} | {f"premier:{int(t)}" for t in tids}
        pre = tuple(f"{k}:{int(p)}:" for p in pids for k in ("tips", "watch"))
        with self._lock:
            return any(st["status"] in ("queued", "running") and (k in heads or k.startswith(pre))
                       for k, st in self._state.items())

    def states(self) -> dict[str, dict]:
        """Every background job this server ran since it started: {key: {status, t, error}}."""
        with self._lock:
            return {k: {"status": v["status"], "t": v.get("t", 0), "error": v.get("error", "")} for k, v in self._state.items()}

    def _set(self, key: str, **kw) -> None:
        with self._lock:
            self._state.setdefault(key, {"status": "queued", "log": [], "error": "", "t": time.time()}).update(kw)

    def _log(self, key: str, msg: str) -> None:
        with self._lock:
            st = self._state.get(key)
            if st is not None:
                st["log"] = (st["log"] + [msg])[-40:]

    # ---- work -------------------------------------------------------------
    def submit_import(self, pid: int) -> str:
        key = f"import:{pid}"
        if not self.busy(key):
            with self._lock:
                self._state[key] = {"status": "queued", "log": [], "error": "", "t": time.time()}
            self.ex.submit(self._import, key, pid)
        return key

    def _import(self, key: str, pid: int) -> None:
        p = self.store.profile(pid)
        if p is None:
            self._set(key, status="error", error="Player was deleted")
            return
        self._set(key, status="running")
        try:
            cfg = self.store.build_config(p)
            client = pipeline.get_client(cfg)
            client.on_wait = lambda m: self._log(key, m)
            p = self.follow_rename(p, client, lambda m: self._log(key, m))          # 4.57
            self._log(key, f"· Importing {p.riot_id} ({p.region.upper()}) ...")
            res = import_games(client, p.region, p.platform, p.name, p.tag, self.games(pid),
                               cfg.path(cfg.paths.cache_dir), lambda m: self._log(key, m),
                               full_limit=FULL_LIMIT, stored_limit=STORED_LIMIT)
            self.save_account(pid, client)
            if res.get("offline"):                     # 5.106: HenrikDev is down: keep everything, try again later
                self.store.set("henrik_down", str(int(time.time())))
                self._log(key, f"! HenrikDev isn't answering right now. Your {res['total']} games stay as they are "
                               f"(older ones rebuilt from the cache: {res['full']} new); Nexus tries again by itself "
                               f"in {RETRY_DOWN_S // 60} minutes.")
                self.retry_later(pid)
                self._set(key, status="done")
                return
            self.store.set("henrik_down", "")
            self._log(key, f"✓ {res['total']} games ({res['full']} new with round data, {res['stored']} new from the archive)")
            # rank + RR per game for Progress (optional). 4.16.4: the live history (last games, current) and the
            # stored one (longer, but only updated when HenrikDev looks the account up) are both merged.
            from ..henrik import mmr_history, mmr_history_recent
            from ..stats.rank import RankStore, parse_entries
            for label, fetch in (("recent rank", mmr_history_recent), ("rank history", mmr_history)):
                try:
                    n = RankStore(self.rank_path(pid)).merge(parse_entries(fetch(client, p.region, p.name, p.tag)))
                    self._log(key, f"· {label}: {n} new games")
                except Exception as e:
                    self._log(key, f"  ! {label}: {e}")
            self._set(key, status="done")
            if res.get("full") or res.get("stored"):
                try:
                    self.focus_update(pid, notify=True)      # 5.144.0: did the last match keep the focus?
                except Exception as e:                       # noqa: BLE001
                    self._log(key, f"  ! focus check: {e}")
                try:
                    self.ask_last(pid)                       # 5.146.0: the coach's question about the last match
                except Exception as e:                       # noqa: BLE001
                    self._log(key, f"  ! the coach's question: {e}")
                try:
                    self.break_check(pid)                    # 5.57: "take a break?" after losses tonight
                except Exception as e:                       # noqa: BLE001
                    self._log(key, f"  ! break check: {e}")
        except Exception as e:
            self._log(key, "✗ " + str(e))
            self._log(key, traceback.format_exc(limit=3))
            self._set(key, status="error", error=str(e) or e.__class__.__name__)

    def retry_later(self, pid: int) -> None:
        """5.106: one more import of this player once RETRY_DOWN_S have passed (HenrikDev was down)."""
        with self._lock:
            if pid in self._retries:
                return
            t = threading.Timer(RETRY_DOWN_S, self._retry, args=(pid,))
            t.daemon = True
            self._retries[pid] = t
        t.start()

    def _retry(self, pid: int) -> None:
        with self._lock:
            self._retries.pop(pid, None)
        if self.store.profile(pid) is not None:
            self.submit_import(pid)

    # ---- 5.144.0: one focus for the next match (stats/nextfocus.py)
    def focus_store(self, pid: int):
        from ..stats import nextfocus as nf
        return nf.Store(self.store.profile_dir(pid) / "stats" / "next_focus.json")

    def focus_matches(self, pid: int) -> list[dict]:
        from ..stats import nextfocus as nf
        from ..stats.aggregate import filter_rows
        data = self.games(pid).load()
        return nf.collect(filter_rows(self.games(pid).rows()), self.store.data_dir / "cache", data.get("puuid") or "",
                          pipeline.load_match_from_file)

    def focus_update(self, pid: int, notify: bool = False) -> dict:
        """Check the matches since the focus was set and keep one going; notify: a push with how the newest one went."""
        from ..stats import nextfocus as nf
        from ..stats.experiments import Experiments
        st, ms = self.focus_store(pid), self.focus_matches(pid)
        was = st.load()
        exps = Experiments(self.store.profile_dir(pid) / "stats" / "experiments.json")
        rep = next((x["metric"] for x in reversed(exps.load()) if x.get("status") == "running"
                    and str(x.get("why", "")).startswith("from")), "")
        d = nf.update(st, ms, rep)
        if d["now"] and d["now"] != was["now"] and nf.measured(d["now"]["key"]):
            exps.start(d["now"]["key"], "your focus for the next match")
        if notify and len(d["log"]) > len(was["log"]) and time.time() - d["log"][-1]["at"] < 6 * 3600:
            from . import push
            v, p = nf.view(d), self.store.profile(pid)
            x = v["last"]
            uids = {m.get("user_id") for t in self.store.all_teams() for m in t.member_list
                    if m.get("pid") == pid and m.get("user_id")} or {p.owner_id if p else None}
            for uid in uids - {None}:
                push.send(self.store, uid, ("Focus kept: " if x["kept"] else "Focus not kept: ") + x["title"],
                          f"{x['map']}: {x['n']} (at most {x['allowed']})." + (f" Next: {v['now']['title']}." if v["now"] else ""),
                          url=f"/profiles/{pid}/experiments", tag=f"focus-{pid}", kind="focus")
        return d

    def focus_view(self, pid: int) -> dict:
        """What's stored, for Home and Today (never reads match files); the first time it's worked out in the background."""
        from ..stats import nextfocus as nf
        st = self.focus_store(pid)
        key = f"nextfocus:{pid}"
        if not st.path.exists() and self.games(pid).path.exists():
            with self._lock:
                first = key not in self._focus_first
                self._focus_first.add(key)
            if first:
                self.ex.submit(self._focus_quiet, pid)
        return nf.view(st.load())

    # ---- 5.146.0: the coach asks about a round before giving its opinion (assist/roundtalk.py)
    def talks(self, pid: int):
        from ..assist.roundtalk import Talks
        return Talks(self.store.profile_dir(pid) / "stats" / "roundtalk.json")

    def callouts(self, match):
        """(x, y) -> callout of this match's map, or None without map data."""
        from ..maps import MapRegistry
        try:
            mi = MapRegistry(self.store.data_dir / "cache").get(match.map_id, match.map_name)
        except Exception:                                    # noqa: BLE001 (no map data: no callouts)
            return None
        return mi.area if mi and mi.callouts else None

    def ask_last(self, pid: int, now: float | None = None) -> dict | None:
        from datetime import datetime

        from ..stats import winprob
        from ..stats.aggregate import filter_rows
        cache = self.store.data_dir / "cache"
        r = max((r for r in filter_rows(self.games(pid).rows()) if r.get("source") == "full" and r.get("match_id")),
                key=lambda r: str(r.get("started_at") or ""), default=None)
        puuid = self.games(pid).load().get("puuid") or ""
        if r is None or not puuid:
            return None
        try:
            if (now or time.time()) - datetime.fromisoformat(r["started_at"].replace("Z", "+00:00")).timestamp() > 86400:
                return None                                  # an older match of a first import: nothing to ask about
            m = pipeline.load_match_from_file(cache / "matches" / f"{r['match_id']}.json")
        except (OSError, ValueError, KeyError, AttributeError):
            return None
        return self.talks(pid).ask_about(m, puuid, winprob.table(cache), self.callouts(m), now) if puuid in m.players else None

    def submit_talk(self, pid: int, match, number: int, puuid: str, said: str, llm_choice: str = "") -> str:
        key = f"talk:{pid}:{match.match_id}:{number}"
        if not self.busy(key):
            with self._lock:
                self._state[key] = {"status": "queued", "log": [], "error": "", "t": time.time()}
            self.ex.submit(self._talk, key, pid, match, number, puuid, said, llm_choice)
        return key

    def _talk(self, key: str, pid: int, match, number: int, puuid: str, said: str, llm_choice: str = "") -> None:
        from ..assist import roundtalk as rt
        from ..coach.engine import playbook_for
        from ..coach.llm import user_error
        self._set(key, status="running")
        try:
            p = self.store.profile(pid)
            if p is None:
                raise RuntimeError("Player was deleted")
            rnd = next(r for r in match.rounds if r.number == number)
            area = self.callouts(match)
            asked = rt.question(match, rnd, puuid, area)["text"]
            llm, cfg = self._llm(p, llm_choice)
            notes = pipeline.read_notes(cfg, match.match_id)       # what you said is a round note too: the next report knows it
            if said not in notes.get(number, ""):
                pipeline.write_notes(cfg, match, puuid, {**notes, number: (notes.get(number, "") + "\n" + said).strip()})
            out = rt.reply(llm, p.name, p.language or "English", rt.facts(match, rnd, puuid, area), asked, said,
                           playbook_for(cfg, match.map_name))
            self.talks(pid).put({"match_id": match.match_id, "round": number, "map": match.map_name, "asked": asked, "said": said,
                                 "reply": out, "model": getattr(llm, "model", ""), "t": time.time()})
            self._set(key, status="done")
        except Exception as e:                                   # noqa: BLE001 (shown under the question)
            log.warning("round talk: %s", e)
            self._set(key, status="error", error=user_error(e))

    def _focus_quiet(self, pid: int) -> None:
        try:
            self.focus_update(pid)
        except Exception:                                    # noqa: BLE001 (a line on Home: never worth an error)
            log.exception("next focus")

    def break_check(self, pid: int, now=None) -> list[int]:
        """5.57: after new games: when tonight's session ends on 2+ losses in a row, a push ("Take a break?") to the
        player's own account (linked on a team, or the owner of the profile), once per session and length."""
        from datetime import date

        from ..stats.sessions import break_nudge
        from . import push
        p = self.store.profile(pid)
        if p is None:
            return []
        nb = break_nudge(self.games(pid).rows(), now)
        if nb is None:
            return []
        uids = {m.get("user_id") for t in self.store.all_teams() for m in t.member_list if m.get("pid") == pid and m.get("user_id")}
        uids = uids or {p.owner_id}
        sent = []
        for uid in uids:
            key = f"breaknudge:{pid}:{uid}:{date.today().isoformat()}"
            if int(self.store.get(key) or 0) >= nb["losses"]:
                continue
            self.store.set(key, str(nb["losses"]))
            push.send(self.store, uid, "Take a break?", nb["text"], url=f"/profiles/{pid}/progress#when", tag=f"break-{pid}", kind="break")
            sent.append(uid)
        return sent

    def follow_rename(self, p, client, log=lambda m: None):
        """4.57: a player who changed their Riot ID keeps their profile. The account id (puuid) from their games
        says who they are now; the profile takes the new name (its games, drills and notes stay). A player you added
        again under the new name with no games yet is folded in: their team places go to this one. -> the profile"""
        from ..henrik import account_by_puuid
        puuid = self.games(p.id).load().get("puuid") or ""
        if not puuid:
            return p
        try:
            acc = account_by_puuid(client, puuid)
        except Exception as e:                       # not worth stopping the import for
            log(f"  ! couldn't check the Riot ID: {e}")
            return p
        self._accounts[p.id] = acc
        name, tag = str(acc.get("name") or "").strip(), str(acc.get("tag") or "").strip().lstrip("#")
        if not name or not tag or (name.lower(), tag.lower()) == (p.name.lower(), p.tag.lower()):
            return p
        new = f"{name}#{tag}"
        dup = next((q for q in (self.store.profiles(p.owner_id) if p.owner_id is not None else [])
                    if q.id != p.id and (q.name.lower(), q.tag.lower()) == (name.lower(), tag.lower())), None)
        if dup is not None:
            if self.games(dup.id).load()["games"] or self.store.jobs(dup.id, 1):
                log(f"  ! {p.riot_id} is now {new}, but you also have {new} with games of its own: "
                    "delete the one you don't want, then import again")
                return p
            self._fold(dup.id, p.id)
            log(f"· {new} (added again, no games yet) folded into this player")
        self.store.update_profile(p.id, name=name, tag=tag)
        log(f"· {p.riot_id} is now {new}: renamed (their games stay)")
        return self.store.profile(p.id) or p

    def save_account(self, pid: int, client) -> None:
        """The player card picked in game (its id) and the account level, kept with the games for Home's header.
        Uses the lookup follow_rename just made; a first import (no account id before it) asks once."""
        from ..henrik import account_by_puuid
        gs = self.games(pid)
        data = gs.load()
        acc = self._accounts.pop(pid, None)
        if acc is None and data.get("puuid"):
            try:
                acc = account_by_puuid(client, data["puuid"])
            except Exception:                        # noqa: BLE001 (the banner isn't worth failing an import for)
                return
        if not acc:
            return
        card = acc.get("card")
        cid = str((card.get("id") if isinstance(card, dict) else card) or "").lower()
        data["account"] = {"card": cid if CARD_RE.fullmatch(cid) else "", "level": acc.get("account_level")}
        gs.save(data)

    def _fold(self, gone: int, keep: int) -> None:
        """A duplicate without games goes; its team places go to the one we keep."""
        import shutil
        owner = (self.store.profile(keep) or self.store.profile(gone)).owner_id
        for t in self.store.teams(owner) if owner is not None else []:
            ms = t.member_list
            if not any(m.get("pid") == gone for m in ms):
                continue
            have = any(m.get("pid") == keep for m in ms)
            out = []
            for m in ms:
                if m.get("pid") == gone:
                    if have:
                        continue
                    m = {**m, "pid": keep}
                out.append(m)
            self.store.update_team(t.id, members=out)
        self.store.delete_profile(gone)
        shutil.rmtree(self.store.profile_dir(gone), ignore_errors=True)
        from .. import docstore
        docstore.delete_under(self.store.profile_dir(gone))

    def submit_tips(self, pid: int, map_name: str, queue: str, all_rows: list[dict], llm_choice: str = "") -> str:
        key = f"tips:{pid}:{slug(map_name)}:{queue}"
        if not self.busy(key):
            with self._lock:
                self._state[key] = {"status": "queued", "log": [], "error": "", "t": time.time()}
            self.ex.submit(self._tips, key, pid, map_name, queue, all_rows, llm_choice)
        return key

    def _tips(self, key: str, pid: int, map_name: str, queue: str, all_rows: list[dict], llm_choice: str = "") -> None:
        from ..stats.aggregate import filter_rows
        from ..stats.tips import write_tips
        p = self.store.profile(pid)
        if p is None:
            self._set(key, status="error", error="Player was deleted")
            return
        self._set(key, status="running")
        try:
            cfg = self.store.build_config(p)
            llm, cfg = self._llm(p, llm_choice)
            self._log(key, f"· Writing tips for {map_name} with {llm.model} ...")
            rows = filter_rows(self.games(pid).rows(), queue)
            out = write_tips(llm, rows, map_name, p.language, all_rows)
            out["_created"] = time.time()
            path = self.tips_path(pid, map_name, queue)
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic.write_json(path, out, ensure_ascii=False)
            self._set(key, status="done")
        except Exception as e:
            self._log(key, "✗ " + str(e))
            self._set(key, status="error", error=str(e) or e.__class__.__name__)

    # ---- pro & videos ---------------------------------------------------------
    def watch_path(self, pid: int, queue: str) -> Path:
        return self.store.profile_dir(pid) / "stats" / f"watch_{queue}.json"

    def read_watch(self, pid: int, queue: str) -> dict:
        """{"by_pro": {pro name: {queries, guide, errors, _created}}}. Files from before 2.16 had one
        guide for the closest pro; it's kept under the key "" (= whoever is closest)."""
        p = self.watch_path(pid, queue)
        try:
            d = json.loads(p.read_text()) if p.exists() else {}
        except ValueError:
            d = {}
        if "by_pro" not in d:
            d = {"by_pro": {"": d}} if d.get("queries") else {"by_pro": {}}
        return d

    def submit_watch(self, pid: int, queue: str, prof: dict, matches: list[dict], jobs: list[dict], llm_choice: str = "") -> str:
        """jobs: [{"pro": name, "queries": [...]}], one guide (and one model run) per pro."""
        key = f"watch:{pid}:{queue}"
        if not self.busy(key):
            with self._lock:
                self._state[key] = {"status": "queued", "log": [], "error": "", "t": time.time()}
            self.ex.submit(self._watch, key, pid, queue, prof, matches, jobs, llm_choice)
        return key

    def _watch(self, key: str, pid: int, queue: str, prof: dict, matches: list[dict], jobs: list[dict], llm_choice: str = "") -> None:
        from ..stats.tips import write_watch_guide
        from ..stats.youtube import search
        p = self.store.profile(pid)
        if p is None:
            self._set(key, status="error", error="Player was deleted")
            return
        self._set(key, status="running")
        yt_key = self.store.get("youtube_api_key")
        llm, llm_error = None, None
        try:
            llm, cfg = self._llm(p, llm_choice)
        except Exception as e:
            llm, llm_error = None, f"Coach: {e}"
        produced = False
        all_errors = []
        for n, job in enumerate(jobs, 1):
            pro, queries = job["pro"], job["queries"]
            out = {"pro": pro, "queries": queries, "guide": None, "errors": [], "_created": time.time()}
            if yt_key:
                self._log(key, f"· {pro}: searching YouTube ...")
                for q in queries:
                    try:
                        q["videos"] = search(yt_key, q["query"], self.store.data_dir / "cache")
                    except Exception as e:
                        out["errors"].append(f"YouTube: {e}")
                        break                       # same error for every query (bad key, quota)
            if llm:
                self._log(key, f"· {pro} ({n}/{len(jobs)}): writing what to watch for with {llm.model} ...")
                try:
                    out["guide"] = write_watch_guide(llm, prof, matches, queries, p.language, pro=pro)
                except Exception as e:
                    out["errors"].append(f"Coach: {e}")
            elif llm_error:
                out["errors"].append(llm_error)
            produced = produced or out["guide"] is not None or any(q.get("videos") for q in queries)
            all_errors += out["errors"]
            saved = self.read_watch(pid, queue)              # merge: other pros' guides stay
            saved["by_pro"][pro] = out
            path = self.watch_path(pid, queue)
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic.write_json(path, saved, ensure_ascii=False)
        if not produced:
            self._set(key, status="error", error="; ".join(dict.fromkeys(all_errors)) or "nothing produced")
        else:
            self._set(key, status="done")

    # ---- Premier team setup --------------------------------------------------
    def submit_premier(self, tid: int, owner_id: int, name: str, tag: str, region: str) -> str:
        key = f"premier:{tid}"
        if not self.busy(key):
            with self._lock:
                self._state[key] = {"status": "queued", "log": [], "error": "", "t": time.time()}
            self.ex.submit(self._premier, key, tid, owner_id, name, tag, region)
        return key

    def _client(self):
        from .store import Profile
        dummy = Profile(id=0, owner_id=None, name="", tag="", region="eu", platform="pc", mode="both",
                        language="English", playbook="", created_at="")
        cfg = self.store.build_config(dummy)
        return pipeline.get_client(cfg)

    def _premier(self, key: str, tid: int, owner_id: int, name: str, tag: str, region: str) -> None:
        from ..henrik import account_by_puuid, premier_history, premier_team
        self._set(key, status="running")
        try:
            team = self.store.team(tid)
            if team is None:
                raise RuntimeError("Team was deleted")
            client = self._client()
            self._log(key, f"· Looking up Premier team {name}#{tag} ({region.upper()}) ...")
            data = premier_team(client, name, tag, region)
            members = [m for m in data.get("member") or [] if m.get("puuid")]
            named = sum(1 for m in members if m.get("name") and m.get("tag"))
            self._log(key, f"· HenrikDev returned {len(members)} members ({named} with names)"
                           f"{' · team id ' + str(data.get('id'))[:8] if data.get('id') else ''}")

            # the team's latest Premier matches: who plays, and everyone's name#tag
            appearances: dict[str, int] = {}
            names: dict[str, tuple[str, str]] = {}
            roster_ids: list[str] = []        # from the match data's Premier roster of this team
            side_ids: list[str] = []          # players on the side where one of your players was
            mine = {(p.name.lower(), p.tag.lower()) for p in self.store.profiles(owner_id)}
            try:
                hist = premier_history(client, name, tag, region)[:10]
                self._log(key, f"· Reading the last {len(hist)} Premier match{'es' if len(hist) != 1 else ''} ...")
                for h in hist:
                    try:
                        d = client.match(region, h["id"]).get("data") or {}
                    except Exception as e:
                        self._log(key, f"  ! match {h['id'][:8]}: {e}")
                        continue
                    players = d.get("players", []) or []
                    for pl in players:
                        pu = pl.get("puuid")
                        if not pu:
                            continue
                        appearances[pu] = appearances.get(pu, 0) + 1
                        if pl.get("name") and pl.get("tag"):
                            names[pu] = (pl["name"], pl["tag"])
                    our_side = None
                    for t in d.get("teams", []) or []:
                        pr = t.get("premier_roster") or {}
                        if pr and ((pr.get("tag") or "").lower() == tag.lower()
                                   or (pr.get("name") or "").lower() == name.lower()
                                   or (data.get("id") and pr.get("id") == data.get("id"))):
                            our_side = t.get("team_id")
                            for mm in pr.get("members") or []:
                                pu = mm if isinstance(mm, str) else (mm or {}).get("puuid")
                                if pu and pu not in roster_ids:
                                    roster_ids.append(pu)
                    if our_side is None:
                        me = next((pl for pl in players if (str(pl.get("name", "")).lower(), str(pl.get("tag", "")).lower()) in mine), None)
                        our_side = me.get("team_id") if me else None
                    for pl in players:
                        if our_side and pl.get("team_id") == our_side and pl.get("puuid") not in side_ids:
                            side_ids.append(pl["puuid"])
            except Exception as e:
                self._log(key, f"  ! no match history: {e}")

            if not members and roster_ids:
                members = [{"puuid": pu} for pu in roster_ids]
                self._log(key, f"· No member list from the team lookup; using the Premier roster in the match data ({len(members)} players)")
            if not members and side_ids:
                members = [{"puuid": pu} for pu in side_ids]
                self._log(key, f"· No member list; using the {len(members)} players who played on your side")
            if not members:
                regulars = [pu for pu, n in appearances.items() if n >= 2]
                members = [{"puuid": pu} for pu in regulars]
                if members:
                    self._log(key, f"· No member list; using the {len(members)} players who appear in 2+ of the team's matches")
            if not members:
                raise RuntimeError("HenrikDev returned no members for this team, and its Premier matches don't show who's on it. "
                                   "Add yourself as a player first (then your side of the match is used), or create the team "
                                   "by hand and pick the players under Members & maps.")

            roster = []
            for m in members:
                pu = m["puuid"]
                n, t = m.get("name"), m.get("tag")
                if not (n and t) and pu in names:
                    n, t = names[pu]
                if not (n and t):
                    try:
                        acc = account_by_puuid(client, pu)
                        n, t = acc.get("name"), acc.get("tag")
                    except Exception as e:
                        self._log(key, f"  ! name lookup for a member failed: {e}")
                if n and t:
                    roster.append({"puuid": pu, "name": n, "tag": t})
                else:
                    self._log(key, f"  ! skipped one member: name not available ({pu[:8]}…)")
            if not roster:
                raise RuntimeError("Could not find the members' names (HenrikDev returned only player ids)")
            self._log(key, f"· Roster: {', '.join(m['name'] + '#' + m['tag'] for m in roster)}")

            # players in your workspace (existing ones are reused, roles you set are kept)
            old = {m["pid"]: m for m in team.member_list}
            new_members, pids = [], []
            ranked = sorted(roster, key=lambda m: -appearances.get(m["puuid"], 0))
            for i, m in enumerate(ranked):
                prof = self.store.find_profile(owner_id, m["name"], m["tag"])
                if prof is None:
                    pid = self.store.create_profile(owner_id, m["name"], m["tag"], region)
                    self._log(key, f"  + added player {m['name']}#{m['tag']}")
                else:
                    pid = prof.id
                prev = old.get(pid, {})
                kind = prev.get("kind") or ("starter" if i < 5 else "sub")
                new_members.append({**prev, "pid": pid, "kind": kind, "roles": prev.get("roles", []), "puuid": m["puuid"],
                                    "premier_games": appearances.get(m["puuid"], 0)})
                pids.append(pid)
            for pid, m in old.items():                     # keep manually added members
                if pid not in pids:
                    new_members.append(m)
            info = {**team.premier_info,                 # keeps settings like follow_pool
                    "name": data.get("name", name), "tag": data.get("tag", tag), "region": region,
                    "id": data.get("id", ""), "placement": data.get("placement") or {}, "stats": data.get("stats") or {},
                    "synced_at": time.time()}
            self.store.update_team(tid, members=new_members, premier=info,
                                   name=team.name if team.name and team.name != "…" else info["name"])
            self._log(key, f"✓ {len(roster)} players · starters by Premier appearances (change them under Members & maps); "
                           "importing their stats now")
            self._set(key, status="done")
            for pid in pids:
                self.submit_import(pid)
        except Exception as e:
            self._log(key, "✗ " + str(e))
            self._set(key, status="error", error=str(e) or e.__class__.__name__)

    # ---- team files --------------------------------------------------------------
    def team_dir(self, tid: int) -> Path:
        return self.store.data_dir / "teams" / str(tid)

    def read_plans(self, tid: int, map_name: str) -> dict | None:
        p = self.team_dir(tid) / "plans" / f"{slug(map_name)}.json"
        try:
            return json.loads(p.read_text()) if p.exists() else None
        except ValueError:
            return None

    def read_focus(self, tid: int, week: str | None = None) -> dict | None:
        d = self.team_dir(tid) / "focus"
        if week is None:
            files = sorted(d.glob("*.json")) if d.exists() else []
            if not files:
                return None
            p = files[-1]
        else:
            p = d / f"{week}.json"
        try:
            return json.loads(p.read_text()) if p.exists() else None
        except ValueError:
            return None

    def my_focus(self, team, uid: int) -> dict | None:
        """This week's focus for the player you're linked to in this team (dashboard)."""
        mine = next((m for m in team.member_list if m.get("user_id") == uid), None)
        if mine is None:
            return None
        f = self.read_focus(team.id)
        p = (f or {}).get("players", {}).get(str(mine["pid"]))
        return {"week": f["week"], **p} if p and p.get("focus") else None

    AUTO = "auto"            # the model set for automatic jobs (Settings › Models)

    def _llm(self, profile, choice: str | None = None):
        """The model for one job: choice from the run button ("" = local default, AUTO = the automatic-jobs model)."""
        from ..coach.llm import make_llm
        cfg = self.store.build_config(profile)
        cfg.llm = self.store.get("llm_auto") if choice == self.AUTO else (choice or "")
        llm = make_llm(cfg)
        llm.check()
        return llm, cfg

    # ---- decision quiz from your own rounds -------------------------------------------
    def quiz_path(self, pid: int) -> Path:
        return self.store.profile_dir(pid) / "stats" / "quiz.json"

    def read_quiz(self, pid: int) -> dict:
        try:
            return json.loads(self.quiz_path(pid).read_text())
        except (OSError, ValueError):
            return {}

    def save_quiz(self, pid: int, data: dict) -> None:
        p = self.quiz_path(pid)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False))
        tmp.replace(p)

    # ---- your own focus pick (from a quiz question or a report line) ----------------
    def own_focus_path(self, pid: int) -> Path:
        return self.store.profile_dir(pid) / "stats" / "own_focus.json"

    def read_own_focus(self, pid: int, week: str | None = None) -> dict | None:
        """This week's own pick (None if not set or from another week)."""
        from ..stats.weekly import week_id
        try:
            d = json.loads(self.own_focus_path(pid).read_text())
        except (OSError, ValueError):
            return None
        return d if d.get("week") == (week or week_id()) and d.get("focus") else None

    def set_own_focus(self, pid: int, focus: dict | None) -> None:
        from ..stats.weekly import week_id
        p = self.own_focus_path(pid)
        if not focus:
            p.unlink(missing_ok=True)
            return
        p.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_json(p, {**focus, "week": week_id(), "set_at": time.time()}, ensure_ascii=False)

    def submit_quiz(self, pid: int, llm_choice: str = "") -> str:
        key = f"quiz:{pid}"
        if not self.busy(key):
            with self._lock:
                self._state[key] = {"status": "queued", "log": [], "error": "", "t": time.time()}
            self.ex.submit(self._quiz, key, pid, llm_choice)
        return key

    def _quiz(self, key: str, pid: int, llm_choice: str = "") -> None:
        from ..maps import MapRegistry
        from ..parse import parse_match
        from ..stats.quiz import moments, pick, write_quiz
        self._set(key, status="running")
        try:
            p = self.store.profile(pid)
            if p is None:
                raise RuntimeError("Player was deleted")
            data = self.games(pid).load()
            rows = sorted((r for r in data["games"].values() if r.get("source") == "full"),
                          key=lambda r: r.get("started_at", ""), reverse=True)[:20]
            cache = self.store.data_dir / "cache"
            reg = MapRegistry(cache)
            found, read = [], 0
            for r in rows:
                f = cache / "matches" / f"{r['match_id']}.json"
                if not f.exists():
                    continue
                read += 1
                try:
                    m = parse_match(json.loads(f.read_text()))
                    me = m.players.get(data.get("puuid", "")) or m.find_player(p.name, p.tag)
                    if me is None:
                        continue
                    try:
                        mi = reg.get(m.map_id, m.map_name)
                    except Exception:
                        mi = None
                    found += moments(m, me.puuid, mi)
                except Exception as e:
                    self._log(key, f"  ! skipped a match: {e}")
            picked = pick(found)
            self._log(key, f"· {len(found)} moments in your last {read} games with round data, {len(picked)} picked")
            if len(picked) < 3:
                raise RuntimeError("Not enough moments yet: play a few more games and press Import on Stats & maps.")
            llm, cfg = self._llm(p, llm_choice)
            self._log(key, f"· writing the questions with {llm.model} ...")
            qs = write_quiz(llm, picked, p.language, self.read_quiz(pid).get("bank") or [])
            if not qs:
                raise RuntimeError("The model's answer had no usable questions; try again.")
            old = self.read_quiz(pid)
            self.save_quiz(pid, {"created": time.time(), "model": llm.model, "questions": qs,
                                 "results": (old.get("results") or [])[-60:], "bank": (old.get("bank") or [])[-40:],
                                 "again": old.get("again") or [], "learned": old.get("learned") or 0})
            self._log(key, f"✓ {len(qs)} questions")
            self._set(key, status="done")
        except Exception as e:
            self._log(key, "✗ " + str(e))
            self._set(key, status="error", error=str(e) or e.__class__.__name__)

    # ---- team comps from the web (4.10) ---------------------------------------------------
    def read_webcomps(self, tid: int) -> dict:
        """{map lower: {map, comps, sources, errors, at, model}} found for this team so far."""
        try:
            return json.loads((self.team_dir(tid) / "webcomps.json").read_text())
        except (OSError, ValueError):
            return {}

    def save_webcomps(self, tid: int, data: dict) -> None:
        p = self.team_dir(tid) / "webcomps.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False))
        tmp.replace(p)

    def submit_webcomps(self, tid: int, maps: list[str], language: str, llm_choice: str = "") -> str:
        key = f"webcomps:{tid}"
        if not self.busy(key):
            with self._lock:
                self._state[key] = {"status": "queued", "log": [], "error": "", "t": time.time()}
            self.ex.submit(self._webcomps, key, tid, maps, language, llm_choice)
        return key

    def _webcomps(self, key, tid, maps, language, llm_choice: str = "") -> None:
        from ..coach.websearch import searcher
        from ..stats.webcomps import fetch
        self._set(key, status="running")
        try:
            team = self.store.team(tid)
            prof = self.store.profile(team.member_list[0]["pid"]) if team and team.member_list else None
            if prof is None:
                raise RuntimeError("Team has no players")
            search = searcher(self.store)
            if search is None:
                raise RuntimeError("Web search is off: an admin turns it on under Settings › Web search.")
            llm, cfg = self._llm(prof, llm_choice)
            found = 0
            for i, m in enumerate(maps, 1):
                self._log(key, f"· {m} ({i}/{len(maps)}): searching, reading with {llm.model} ...")
                try:
                    out = fetch(search, llm, m, language)
                except Exception as e:
                    self._log(key, f"  ! {m}: {e}")
                    continue
                for err in out["errors"]:
                    self._log(key, f"  ! {err}")
                data = self.read_webcomps(tid)              # read again: never drop what another run saved
                if out["comps"] or m.lower() not in data:
                    data[m.lower()] = out
                    self.save_webcomps(tid, data)
                found += len(out["comps"])
                self._log(key, f"  {len(out['comps'])} comp(s) from {len(out['sources'])} source(s)"
                          if out["comps"] else "  no full comp in the sources (kept what was there before)")
            if not found:
                raise RuntimeError("The sources named no full comp. Try again later or with another model.")
            self._set(key, status="done")
        except Exception as e:
            self._log(key, "✗ " + str(e))
            self._set(key, status="error", error=str(e) or e.__class__.__name__)

    # ---- game plans -----------------------------------------------------------------
    def submit_plans(self, tid: int, items: list[dict], language: str, post: dict | None = None, llm_choice: str = "") -> str:
        """items: [{map, facts, lineup, callouts, notes, tips}]"""
        key = f"plans:{tid}"
        if not self.busy(key):
            with self._lock:
                self._state[key] = {"status": "queued", "log": [], "error": "", "t": time.time()}
            self.ex.submit(self._plans, key, tid, items, language, post, llm_choice)
        return key

    def _plans(self, key, tid, items, language, post, llm_choice: str = "") -> None:
        from ..stats.gameplans import write_plans
        self._set(key, status="running")
        try:
            team = self.store.team(tid)
            prof = self.store.profile(team.member_list[0]["pid"]) if team and team.member_list else None
            if prof is None:
                raise RuntimeError("Team has no players")
            llm, cfg = self._llm(prof, llm_choice)
            d = self.team_dir(tid) / "plans"
            d.mkdir(parents=True, exist_ok=True)
            for i, it in enumerate(items, 1):
                self._log(key, f"· {it['map']} ({i}/{len(items)}) with {llm.model} ...")
                try:
                    from ..coach.engine import load_playbook
                    pb = load_playbook(self.store.team_playbook_path(tid), it["map"])          # 5.33
                    out = write_plans(llm, it["map"], it["facts"], it["lineup"], it["callouts"], it["notes"], it["tips"], language,
                                      opponent=it.get("opponent"), playbook=pb)
                    out["_created"] = time.time()
                    atomic.write_json(d / f"{slug(it['map'])}.json", out, ensure_ascii=False)
                except Exception as e:
                    self._log(key, f"  ! {it['map']}: {e}")
            self._set(key, status="done")
            if post:
                self._post_prep(key, tid, post)
        except Exception as e:
            self._log(key, "✗ " + str(e))
            self._set(key, status="error", error=str(e) or e.__class__.__name__)

    def _post_prep(self, key, tid, post) -> None:
        from ..discord import post as dpost, prep_embeds
        team = self.store.team(tid)
        url = (team.discord_info or {}).get("prep_url") or (team.discord_info or {}).get("focus_url")
        if not url:
            return
        plans = {m["map"]: self.read_plans(tid, m["map"]) for m in post["maps"]}
        try:
            dpost(url, f"**{team.name}**: comps and game plans for {', '.join(m['map'] for m in post['maps'])}",
                  prep_embeds(team.name, post["maps"], plans))
            self._log(key, "✓ posted to Discord")
        except Exception as e:
            self._log(key, f"! Discord: {e}")

    def submit_post_prep(self, tid: int, post: dict) -> str:
        key = f"post:{tid}"
        with self._lock:
            self._state[key] = {"status": "queued", "log": [], "error": "", "t": time.time()}

        def run():
            self._set(key, status="running")
            self._post_prep(key, tid, post)
            st = self.status(key) or {}
            bad = next((l for l in st.get("log", []) if l.startswith("! Discord")), None)
            self._set(key, status="error" if bad else "done", error=bad or "")
        self.ex.submit(run)
        return key

    # ---- weekly focus -----------------------------------------------------------------
    def submit_focus(self, tid: int, week: str, items: list[dict], language: str, post: bool = False, llm_choice: str = "") -> str:
        """items: [{pid, name, roles, facts}]"""
        key = f"focus:{tid}"
        if not self.busy(key):
            with self._lock:
                self._state[key] = {"status": "queued", "log": [], "error": "", "t": time.time()}
            self.ex.submit(self._focus, key, tid, week, items, language, post, llm_choice)
        return key

    def _focus(self, key, tid, week, items, language, post, llm_choice: str = "") -> None:
        from ..stats.weekly import FALLBACK_AFTER, fallback_focus, write_focus
        self._set(key, status="running")
        fails_key = f"focusfail:{tid}:{week}"
        try:
            team = self.store.team(tid)
            prof = self.store.profile(items[0]["pid"]) if items else None
            if team is None or prof is None:
                raise RuntimeError("Team has no players")
            try:
                llm, cfg = self._llm(prof, llm_choice)
            except Exception as e:                      # 5.62: no model: tell the owner, after a few tries do without it
                n = int(self.store.get(fails_key) or 0) + 1
                self.store.set(fails_key, str(n))
                self._focus_failed(team, week, e, n, FALLBACK_AFTER)
                if n < FALLBACK_AFTER:
                    raise
                llm = None
            out = {"week": week, "created": time.time(), "model": llm.model if llm else "", "players": {}}
            for i, it in enumerate(items, 1):
                self._log(key, f"· {it['name']} ({i}/{len(items)}) ...")
                try:
                    f = write_focus(llm, it["facts"], language) if llm else fallback_focus(it["facts"])
                except Exception as e:
                    self._log(key, f"  ! {it['name']}: {e}: written from the numbers instead")
                    f = fallback_focus(it["facts"])      # 5.62: not an empty card
                out["players"][str(it["pid"])] = {"name": it["name"], "roles": it["roles"], **f}
                self._focus_goal(it["pid"], f)
            d = self.team_dir(tid) / "focus"
            d.mkdir(parents=True, exist_ok=True)
            atomic.write_json(d / f"{week}.json", out, ensure_ascii=False)
            self._set(key, status="done")
            if post:
                self.post_focus(tid, key)
        except Exception as e:
            self._log(key, "✗ " + str(e))
            self._set(key, status="error", error=str(e) or e.__class__.__name__)

    def _focus_failed(self, team, week: str, e: Exception, n: int, limit: int) -> None:
        """5.62: the weekly focus couldn't be written (the model isn't reachable): the owner hears it the first time,
        and when it's written from the numbers instead."""
        from . import push
        if n != 1 and n != limit:
            return
        what = (f"The weekly focus couldn't be written: {str(e)[:140]}. Nexus tries again every hour; after {limit} tries "
                "it writes it from the numbers alone.") if n == 1 else "The model still can't be reached: this week's focus is written from the numbers alone."
        try:
            push.send(self.store, team.owner_id, f"{team.name}: weekly focus", what, url=f"/teams/{team.id}/focus",
                      tag=f"focus-{team.id}", kind="report")
        except Exception:                                  # noqa: BLE001 (never stops the job)
            pass

    def coach_extras(self, pid: int, rows: list[dict], cache_dir) -> dict:
        """4.15: what makes the coach's picture of a player more reliable: weighted / buy / opponent numbers,
        replay-file numbers, goals and their results, and the player's post-match check-ins."""
        from ..stats import evidence, goals as gl, replaystats
        out: dict = {}
        try:
            ev = evidence.facts(rows)
            if ev:
                out["context"] = ev
        except Exception:
            pass
        try:
            gs = gl.facts(self.goals(pid).refresh(rows))
            if gs:
                out["goals"] = gs
        except Exception:
            pass
        try:
            puuid = self.games(pid).load().get("puuid", "")
            rdir = self.store.data_dir / "replays"
            rp = replaystats.facts(replaystats.player(rdir, cache_dir, rows, puuid),
                                   replaystats.ults(rdir, cache_dir, rows, puuid))          # 5.139.0: + ultimates
            if rp:
                out["replay_files"] = rp
        except Exception:
            pass
        ci = self.checkin_facts(pid)
        if ci:
            out["check_ins"] = ci
        try:
            from ..stats import drills as dr                 # 4.66: what he drilled and how it went
            from ..stats import drillgoals as dg
            sd_ = self.games(pid).path.parent
            runs_ = dr.read_runs(sd_)
            dp = dr.coach_facts(runs_, goals=dg.status(dg.read(sd_), runs_))
            if dp:
                out["drill_practice"] = dp
        except Exception:
            pass
        try:
            from ..stats import sessions
            w = sessions.facts(rows)
            if w:
                out["when_they_play_best"] = w           # 4.17
        except Exception:
            pass
        try:
            from ..stats import peers
            pr = peers.facts(rows)
            if pr:
                out["you_vs_your_rank"] = pr               # 4.18
        except Exception:
            pass
        return out

    def checkin_facts(self, pid: int) -> dict | None:
        """The player's own check-ins over his teams (last 10 matches)."""
        from ..stats import checkins as ck
        items = []
        for t in self.store.all_teams():
            if any(m.get("pid") == pid for m in t.member_list):
                items += ck.of_player(ck.load(self.team_dir(t.id)), pid)
        return ck.player_facts(items) if items else None

    def goals(self, pid: int):
        from ..stats.goals import GoalStore
        return GoalStore(self.store.profile_dir(pid) / "stats" / "goals.json")

    def _focus_goal(self, pid: int, f: dict) -> None:
        """4.15: the focus' number to watch becomes a measurable goal for the next 10 games."""
        from ..stats.goals import parse_target
        from ..stats.progress import METRICS, metric_for
        n = (f or {}).get("number_to_watch") or {}
        key = n.get("metric_key") if n.get("metric_key") in METRICS else metric_for(n.get("metric", ""))
        target = parse_target(key, n.get("goal")) if key else None
        if key and target is not None:
            try:
                self.goals(pid).add(key, target, self.games(pid).rows(), text=f.get("focus", ""), source="weekly focus")
            except OSError:
                pass

    def post_focus(self, tid: int, key: str | None = None) -> None:
        from ..discord import focus_embeds, post as dpost
        team = self.store.team(tid)
        info = team.discord_info or {}
        url = info.get("focus_url") or info.get("prep_url")
        f = self.read_focus(tid)
        if not url or not f:
            return
        players = [{"name": p["name"], "roles": p.get("roles", []), "focus": p} for p in f["players"].values()]
        try:
            dpost(url, f"**{team.name}**: focus for week {f['week']}", focus_embeds(team.name, f["week"], players))
            info["last_focus_week"] = f["week"]
            self.store.update_team(tid, discord=info)
            if key:
                self._log(key, "✓ posted to Discord")
        except Exception as e:
            if key:
                self._log(key, f"! Discord: {e}")
            else:
                raise

    # ---- schedule ------------------------------------------------------------------------
    def start_scheduler(self, weekly_job, nightly_job=None, every_s: int = 300, extra=None) -> None:
        """weekly_job(team) is called once a week per team at its Discord day/hour (server time);
        nightly_job(team) once a night at the team's sync hour (default 02:00)."""
        def loop():
            while not self._stop.wait(every_s):
                self.last_tick = time.time()
                try:
                    self.tick(weekly_job)
                except Exception:
                    traceback.print_exc()
                if nightly_job:
                    try:
                        self.tick_nightly(nightly_job)
                    except Exception:
                        traceback.print_exc()
                for fn in extra or []:          # e.g. the Premier brief
                    try:
                        fn()
                    except Exception:
                        traceback.print_exc()
        self._stop = threading.Event()
        threading.Thread(target=loop, name="nexus-schedule", daemon=True).start()

    def tick(self, weekly_job, now=None) -> list[int]:
        from datetime import datetime
        from ..stats.weekly import week_id
        now = now or datetime.now()
        started = []
        for t in self.store.all_teams():
            info = t.discord_info or {}
            if not info.get("weekly") or not (info.get("focus_url") or info.get("prep_url")):
                continue
            day, hour = int(info.get("weekly_day", 0)), int(info.get("weekly_hour", 18))
            if now.weekday() == day and now.hour >= hour and info.get("last_focus_week") != week_id(now) \
                    and not self.busy(f"focus:{t.id}") and time.time() - float(info.get("last_try", 0)) > 3600:
                info["last_try"] = time.time()          # don't retry every few minutes if the model is down
                self.store.update_team(t.id, discord=info)
                weekly_job(t)
                started.append(t.id)
        return started

    NIGHTLY_WINDOW_H = 3      # if the server was off at the sync hour, catch up within 3 hours, not at noon

    def tick_nightly(self, nightly_job, now=None) -> list[int]:
        from datetime import datetime
        now = now or datetime.now()
        today = now.strftime("%Y-%m-%d")
        started = []
        for t in self.store.all_teams():
            info = t.sync_info
            hour = int(info.get("hour", 2))
            if not info.get("nightly") or info.get("last_day") == today:
                continue
            if not (hour <= now.hour < hour + self.NIGHTLY_WINDOW_H):
                continue
            if time.time() - float(info.get("last_try", 0)) < 3600 or self.busy(f"premier:{t.id}"):
                continue
            info.update(last_try=time.time(), last_day=today, last_at=time.time())
            self.store.update_team(t.id, sync=info)
            nightly_job(t)
            started.append(t.id)
        return started

    def shutdown(self) -> None:
        if getattr(self, "_stop", None):
            self._stop.set()
        self.ex.shutdown(wait=False, cancel_futures=True)
