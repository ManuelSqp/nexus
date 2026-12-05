"""5.31: Coach › Quality › Compare models: each picked model coaches every labelled match (in the background, one
model after the other); each keeps its latest result (found, made up, seconds a match) next to your 👍 share for it,
best first; Make default sets a compared local model as the coaching model; nexus eval --model A,B does the same."""
import json
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import MATCH_ID, _run_with_model, make_user, setup_admin  # noqa: E402

from nexus import i18n  # noqa: E402
from nexus.web import quality  # noqa: E402

ROOT = Path(__file__).parents[2]


def _fake_models(monkeypatch, slow: threading.Event | None = None):
    """good:1 cites every finding (finds the labels), bad:1 cites findings that don't exist (made up)."""
    from nexus.coach.ollama import Ollama
    from nexus.web import models

    def chat_json(self, system, user, schema=None, **k):
        if slow is not None:
            slow.wait(5)
        ids = re.findall(r"\bF\d+\b", user)
        if self.model == "bad:1":
            return {"headline": "h", "issues": [{"title": "invented", "findings": ["F999"], "what_happened": "x",
                                                 "do_instead": "y", "practice": "z", "confidence": "solid"}]}
        return {"headline": "h", "issues": [{"title": "real", "findings": ids, "what_happened": "x", "do_instead": "y",
                                             "practice": "z", "confidence": "solid"}]}
    monkeypatch.setattr(Ollama, "check", lambda self: None)
    monkeypatch.setattr(Ollama, "chat_json", chat_json)
    monkeypatch.setattr(models, "local_models", lambda url: ["bad:1", "good:1", "qwen3.8:27b"])


def _labelled(app, monkeypatch):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    j, _ = _run_with_model(app, c, monkeypatch, lambda n: {})
    c.post(f"/jobs/{j.id}/labels", data={"labels": "1, 2: untraded: died without a trade\n3: other: bad call"})
    assert store.quality_labels(MATCH_ID)
    return c, store


def _wait(app, timeout=60):
    cmp = app.extensions["nexus"]["compare"]
    t0 = time.time()
    while cmp.running() and time.time() - t0 < timeout:
        time.sleep(0.05)
    return cmp.status()


def test_compare_two_models(app, monkeypatch):
    c, store = _labelled(app, monkeypatch)
    _fake_models(monkeypatch)
    page = c.get("/quality").data.decode()
    assert 'id="compare"' in page and 'value="ollama:good:1"' in page and "No comparison yet." in page
    r = c.post("/quality/compare", data={"model": ["ollama:good:1", "ollama:bad:1"]})
    assert r.status_code == 302 and r.headers["Location"].endswith("/quality#compare")
    st = _wait(app)
    assert st["status"] == "done" and any(x.startswith("✓ good:1") for x in st["log"]), st
    res = quality.compared(store)
    assert set(res) == {"good:1", "bad:1"}
    good, bad = res["good:1"]["total"], res["bad:1"]["total"]
    assert good["found_by_coaching"] > bad["found_by_coaching"] == 0 and bad["made_up"] == 1 and good["made_up"] == 0
    assert res["good:1"]["choice"] == "ollama:good:1" and res["good:1"]["secs"] is not None
    rows = quality.table(res, {"model": [{"name": "bad:1", "pct": 20, "n": 5}]})
    assert [x["name"] for x in rows] == ["good:1", "bad:1"] and rows[0]["best_found"] and rows[0]["best_made_up"]
    assert rows[1]["liked"] == 20 and rows[0]["liked"] is None and not rows[1]["best_found"]
    names, matches = quality.per_match(res)
    assert names == ["good:1", "bad:1"] and matches[0]["by"]["bad:1"]["made_up"] == 1
    page = c.get("/quality").data.decode()
    assert page.count('name="what" value="default"') == 2 and "Match by match" in page and "Clear results" in page
    assert "The last comparison" in page                       # its log stays until the next one
    # the "With the model" card shows the last model run
    assert json.loads(store.get("quality_last_llm"))["model"] == "bad:1"
    # Make default: only a compared model that's installed
    c.post("/quality/compare", data={"what": "default", "model": "good:1"})
    assert store.get("ollama_model") == "good:1"
    r = c.post("/quality/compare", data={"what": "default", "model": "qwen3.8:27b"}, follow_redirects=True)
    assert store.get("ollama_model") == "good:1" and b"Only a compared model" in r.data
    # again with one of them: only its result changes
    before = res["bad:1"]["at"]
    c.post("/quality/compare", data={"model": ["ollama:good:1"]})
    _wait(app)
    assert set(quality.compared(store)) == {"good:1", "bad:1"} and quality.compared(store)["bad:1"]["at"] == before
    c.post("/quality/compare", data={"what": "clear"})
    assert quality.compared(store) == {}


def test_limits_rights_and_stop(app, monkeypatch):
    c, store = _labelled(app, monkeypatch)
    slow = threading.Event()
    _fake_models(monkeypatch, slow)
    store.set("claude_api_key", "sk-test")                     # a fourth choice: a Claude model
    from nexus.web.models import claude_models
    four = ["ollama:good:1", "ollama:bad:1", "", "claude:" + claude_models(store)[0]]
    assert 'value="' + four[3] + '"' in c.get("/quality").data.decode()
    r = c.post("/quality/compare", data={"model": four}, follow_redirects=True)
    assert b"At most 3 models at once" in r.data and not app.extensions["nexus"]["compare"].running()
    r = c.post("/quality/compare", data={"model": ["ollama:nope:1"]}, follow_redirects=True)
    assert b"Pick one to three models" in r.data
    # someone without admin rights sees the results, can't run, stop or read the log
    u = make_user(app, c, "mate")
    assert u.get("/quality").status_code == 200 and 'id="cmp-form"' not in u.get("/quality").data.decode()
    assert u.post("/quality/compare", data={"model": ["ollama:good:1"]}).status_code == 403
    assert u.get("/quality/compare/status").status_code == 403
    # a running comparison: one at a time, its log on the page, Stop ends it after the match it's on
    c.post("/quality/compare", data={"model": ["ollama:good:1", "ollama:bad:1"]})
    assert app.extensions["nexus"]["compare"].running()
    r = c.post("/quality/compare", data={"model": ["ollama:good:1"]}, follow_redirects=True)
    assert b"A comparison is already running" in r.data and b'id="cmp-log"' in r.data
    assert c.get("/quality/compare/status").get_json()["status"] == "running"
    c.post("/quality/compare", data={"what": "stop"})
    slow.set()
    assert _wait(app)["status"] == "stopped"
    assert "bad:1" not in quality.compared(store)              # stopped before the second model


def test_nothing_labelled(app, monkeypatch):
    c = setup_admin(app)
    _fake_models(monkeypatch)
    r = c.post("/quality/compare", data={"model": ["ollama:good:1"]}, follow_redirects=True)
    assert b"Label some matches first" in r.data and not app.extensions["nexus"]["compare"].running()


def test_eval_compares_from_the_shell(app, monkeypatch, capsys):
    c, store = _labelled(app, monkeypatch)
    _fake_models(monkeypatch)
    from nexus import cli
    cli.main(["eval", "--data", str(store.data_dir), "--model", "good:1,bad:1"])
    out = capsys.readouterr().out
    lines = [x for x in out.splitlines() if x.startswith(("good:1", "bad:1"))]
    assert lines[0].startswith("good:1") and lines[1].startswith("bad:1") and set(quality.compared(store)) == {"good:1", "bad:1"}


def test_german_and_version(app, monkeypatch):
    import nexus
    c, store = _labelled(app, monkeypatch)
    _fake_models(monkeypatch)
    c.post("/quality/compare", data={"model": ["ollama:good:1", "ollama:bad:1"]})
    _wait(app)
    html = i18n.translate_html(c.get("/quality").data.decode(), "de")
    sec = html.split('id="compare"', 1)[1].split("</section>", 1)[0]
    text = re.sub(r"<script.*?</script>|<style.*?</style>|<pre.*?</pre>|<b translate=\"no\">.*?</b>|<span translate=\"no\">.*?</span>",
                  "", sec, flags=re.S)
    left = [x.strip() for x in re.sub(r"<[^>]+>", "\n", text).splitlines()
            if re.search(r"\b(the|The|how|your|Your|each|Each|labelled|found|made|Made|first|models|Compare|Per)\b", x.strip())]
    assert not left, left
    for a in re.findall(r'(?:data-confirm|title)="([^"]*)"', sec):
        assert not re.search(r"\b(the|from now on|Remove)\b", a), a
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    assert all("ß" not in v for v in de.values())
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 31, 0)
    assert "## 5.31.0" in (ROOT / "CHANGELOG.md").read_text()


def test_variants_reasoning_and_playbook(app, monkeypatch):
    """5.34: each model with reasoning off and on, and with and without the playbook; Claude has no reasoning switch."""
    assert quality.runs_of(["ollama:good:1", "claude:x"], ["think", "playbook"]) == [
        "ollama:good:1|think=off", "ollama:good:1|think=off,pb=0", "ollama:good:1|think=on", "ollama:good:1|think=on,pb=0",
        "claude:x", "claude:x|pb=0"]
    assert quality.variant_label("think=on,pb=0") == "reasoning on · no playbook" and quality.variant_label("") == ""
    c, store = _labelled(app, monkeypatch)
    _fake_models(monkeypatch)
    from nexus.coach.ollama import Ollama
    seen = []
    real = Ollama.chat_json
    monkeypatch.setattr(Ollama, "chat_json", lambda self, system, user, schema=None, **k:
                        (seen.append((self.model, self.think, "Team playbook" in system)), real(self, system, user, schema))[1])
    r = c.post("/quality/compare", data={"model": ["ollama:good:1", "ollama:bad:1", ""], "variant": ["think", "playbook"]},
               follow_redirects=True)
    assert b"At most 6 runs at once" in r.data
    c.post("/quality/compare", data={"model": ["ollama:good:1"], "variant": ["think"]})
    assert _wait(app)["status"] == "done"
    res = quality.compared(store)
    assert set(res) == {"good:1 · reasoning off", "good:1 · reasoning on"}
    assert {(m, t) for m, t, _ in seen} == {("good:1", "off"), ("good:1", "on")}
    assert res["good:1 · reasoning on"]["base"] == "good:1"
    rows = quality.table(res, {"model": [{"name": "good:1", "pct": 70, "n": 4}]})
    assert all(x["liked"] == 70 for x in rows)                      # your 👍 for the model, whichever variant
    page = c.get("/quality").data.decode()
    assert "Each with reasoning off and on" in page and "good:1 · reasoning on" in page
    c.post("/quality/compare", data={"what": "default", "model": "good:1 · reasoning on"})
    assert store.get("ollama_model") == "good:1" and store.get("ollama_think") == "on"
