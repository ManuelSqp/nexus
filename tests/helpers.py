"""Shared helpers for the tests (5.10): signing in, users, profiles, uploads, jobs, a Premier team, a fake model.
Fixtures (`app`, `synthetic`) are in conftest.py; tests import helpers from here, never from another test file."""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import synth  # noqa: E402,F401

MATCH_ID = "synthetic-match-0001"
ADMIN_PW = "admin-pass-123"


def prepare_data(data: Path, synthetic) -> None:
    cache = data / "cache"
    (cache / "matches").mkdir(parents=True, exist_ok=True)
    shutil.copy(synthetic["cache"] / "valorant_api_maps.json", cache / "valorant_api_maps.json")
    shutil.copy(synthetic["match"], cache / "matches" / f"{MATCH_ID}.json")


def setup_admin(app, username="manuel"):
    c = app.test_client()
    r = c.post("/setup", data={"username": username, "password": ADMIN_PW, "password2": ADMIN_PW})
    assert r.status_code == 302, r.data
    store = app.extensions["nexus"]["store"]
    store.update_user(store.user_by_name(username).id, vod_dir=app.recordings)
    return c


def login(app, username, password):
    c = app.test_client()
    r = c.post("/login", data={"username": username, "password": password})
    assert r.status_code == 302, r.data
    return c


def make_user(app, admin_client, username, password="user-pass-123", **extra):
    r = admin_client.post("/admin/users", data={"username": username, "password": password, **extra})
    assert r.status_code == 302
    return login(app, username, password)


def send_upload(client, data: bytes, name="clip.mp4"):
    """What the coach page's script does: ask to start, then send the file in chunks."""
    r = client.post("/api/uploads", json={"name": name, "size": len(data)})
    assert r.status_code == 200, r.data
    uid, chunk = r.json["id"], r.json["chunk"]
    for offset in range(0, len(data), chunk):
        r = client.put(f"/api/uploads/{uid}?offset={offset}", data=data[offset:offset + chunk])
        assert r.status_code == 200 and r.json["received"] == min(offset + chunk, len(data))
    return uid


def wait_job(client, jid, timeout=300):
    t0 = time.time()
    while time.time() - t0 < timeout:
        d = client.get(f"/api/jobs/{jid}").get_json()
        if d["status"] in ("done", "error"):
            return d
        time.sleep(0.5)
    raise TimeoutError(jid)


def add_profile(client, name="adv1ce", tag="#LFT"):
    r = client.post("/profiles/new", data={"name": name, "tag": tag, "region": "eu", "platform": "pc",
                                           "mode": "both", "language": "English",
                                           "playbook": "principles: ['trade every entry']"})
    assert r.status_code == 302, r.data
    return int(r.headers["Location"].rstrip("/").split("/")[-1])


def _wait_stats(app, key, timeout=60):
    sr = app.extensions["nexus"]["stats"]
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = sr.status(key)
        if st and st["status"] in ("done", "error"):
            return st
        time.sleep(0.1)
    raise TimeoutError(key)


class _FakeModel:
    """Answers the batch-2 schemas (game plans, weekly focus)."""

    def __init__(self, url, model, *a, **k):
        self.model = "fake-model"

    def check(self):
        pass

    def chat_json(self, system, user, schema):
        props = schema["properties"]
        if "plans" in props:
            players = props["plans"]["items"]["properties"]["steps"]["items"]["properties"]["player"]["enum"]
            return {"plans": [{"title": f"Plan {i}", "side": "attack" if i < 2 else "defense", "idea": "Fake A, lurk B",
                               "when_to_use": "after a won pistol", "timing": "1:20 fake, 1:05 lurk",
                               "if_then": ["If they rotate early, hit A"], "why": "B plants won 60%",
                               "steps": [{"player": p, "what": f"{p} does job {i}"} for p in players]} for i in range(3)]}
        if "number_to_watch" in props:
            return {"focus": "Fall back after the first kill", "why": "KAST 61%", "in_game": ["Fall back", "Call it"],
                    "number_to_watch": {"metric": "KAST", "now": "61%", "goal": "70%"}}
        raise AssertionError(list(props))


def live_stage(monkeypatch, weeks=4):
    """5.57: a Premier stage around today (Wed-Sun weeks from this week on, then a playoff weekend), so tests that
    ask for the coming match days don't depend on the built-in stage still running."""
    from datetime import date, timedelta

    from nexus.stats import premier_schedule as ps
    mon = date.today() - timedelta(days=date.today().weekday())
    ws = [{"week": i + 1, "map": m, "starts": (mon + timedelta(days=7 * i + 2)).isoformat(),
           "ends": (mon + timedelta(days=7 * i + 6)).isoformat()} for i, m in zip(range(weeks), ("Bind", "Ascent", "Haven", "Lotus", "Sunset"))]
    end = mon + timedelta(days=7 * weeks)
    monkeypatch.setattr(ps, "BUILTIN", {"id": "TEST", "source": "test", "weeks": ws,
                                        "playoffs": {"starts": (end + timedelta(days=5)).isoformat(),
                                                     "ends": (end + timedelta(days=6)).isoformat(), "maps": []}})


def _premier_team(app, c, monkeypatch):
    import synth_history as sh
    from nexus import pipeline
    live_stage(monkeypatch)
    history = sh.build_history(30)
    monkeypatch.setattr(pipeline, "get_client", lambda cfg: sh.FakeHenrikPremier(history, full_depth=10, roster_in_match=True))
    store = app.extensions["nexus"]["store"]
    # the importer caches full matches; the fake doesn't, so put them where the team data looks
    cache = Path(store.data_dir) / "cache" / "matches"
    cache.mkdir(parents=True, exist_ok=True)
    for d in history:
        (cache / f"{d['metadata']['match_id']}.json").write_text(json.dumps({"status": 200, "data": d}))
    r = c.post("/teams", data={"premier_name": "Red Squad#RED", "premier_region": "eu"})
    tid = int(r.headers["Location"].rsplit("/", 1)[1])
    assert _wait_stats(app, f"premier:{tid}")["status"] == "done"
    for m in store.team(tid).member_list:
        _wait_stats(app, f"import:{m['pid']}")
    return tid


def _run_with_model(app, c, monkeypatch, answer, parallel=1):
    """One coaching run; answer(n) is called for the n-th model request and may raise. An answer(n, schema) with two
    parameters also gets the JSON schema of the request, to tell the kinds of call apart."""
    import inspect

    from nexus.coach.ollama import Ollama
    pid = add_profile(c)
    ext = app.extensions["nexus"]
    store = ext["store"]
    store.set("ollama_parallel", str(parallel))
    calls = []
    wants_schema = len(inspect.signature(answer).parameters) >= 2

    def chat_json(self, system, user, schema=None, *a, **k):
        calls.append(1)
        return answer(len(calls), schema) if wants_schema else answer(len(calls))
    monkeypatch.setattr(Ollama, "check", lambda self: None)
    monkeypatch.setattr(Ollama, "chat_json", chat_json)
    store.create_job("j1", pid, MATCH_ID, "both", options={"team_review": True})
    ext["runner"]._run("j1")
    return store.job("j1"), calls


def text_lines(html: str, skip_tags=("script", "style"), skip=None) -> list[str]:
    """5.59: the page's visible text, one piece per line, read with an HTML parser (not a regular expression, which
    CodeQL rightly calls bad HTML filtering): leaves out skip_tags and every element skip(tag, attrs) says yes to."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.out, self.skipping, self.depth = [], None, 0

        def handle_starttag(self, tag, attrs):
            if self.skipping:
                if tag == self.skipping:
                    self.depth += 1
                return
            if tag in skip_tags or (skip and skip(tag, dict(attrs))):
                self.skipping, self.depth = tag, 1

        def handle_endtag(self, tag):
            if self.skipping and tag == self.skipping:
                self.depth -= 1
                if self.depth == 0:
                    self.skipping = None

        def handle_data(self, data):
            if not self.skipping:
                self.out.extend(x.strip() for x in data.splitlines() if x.strip())
    p = P()
    p.feed(html)
    p.close()
    return p.out


def page_template(name: str) -> str:
    """A page's template together with its own styles (they moved to static/pages/<name>.css and <name>.late.css),
    for tests that check markup and CSS of one page as one text."""
    web = Path(__file__).parents[1] / "nexus" / "web"
    out = (web / "templates" / f"{name}.html").read_text(encoding="utf-8")
    for css in (f"{name}.css", f"{name}.late.css"):
        f = web / "static" / "pages" / css
        if f.exists():
            out += "\n" + f.read_text(encoding="utf-8")
    return out
