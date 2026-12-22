"""5.156.0: several chats with the coach, each about its own topic, in folders."""
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus.assist import chats as ch  # noqa: E402

H = {"Origin": "http://localhost"}
DAY = 86400


def test_titles():
    assert ch.title_of("  Why do   I die on B?") == "Why do I die on B?"
    t = ch.title_of("Why do I lose so many first duels on defence, and what should I change?")
    assert t == "Why do I lose so many first duels on defence …"


def test_store(tmp_path):
    f = tmp_path / "ask-u1.json"
    f.write_text(json.dumps({"items": [{"q": "Old question", "a": "x", "t": 5.0}]}))          # until 5.155: one conversation
    cs = ch.Chats(f)
    assert [(c["id"], c["title"], c["t"]) for c in cs.load()] == [("first", "Old question", 5.0)]
    a = cs.start("Aim?", now=10)
    assert [c["title"] for c in cs.load()] == ["Aim?", "Old question"] and cs.get("first")["items"][0]["a"] == "x"
    assert cs.add(a, {"q": "Aim?", "a": "y", "t": 11}) and not cs.add("nope", {"q": "", "a": "", "t": 1})
    assert cs.change(a, folder=" Aim  things ") and cs.change("first", title=" New ", folder="AIM things") and not cs.change("nope", title="x")
    assert {c["folder"] for c in cs.load()} == {"Aim things"} and cs.get("first")["title"] == "New"
    cs.change("first", title="  ", folder="")
    assert cs.get("first")["title"] == "New" and cs.get("first")["folder"] == ""
    assert cs.delete("first") and not cs.delete("first") and len(cs.load()) == 1
    for i in range(ch.MAX_CHATS + 3):
        cs.start(f"q{i}", now=100 + i)
    left = cs.load()
    assert len(left) == ch.MAX_CHATS and any(c["id"] == a for c in left) and "q0" not in {c["title"] for c in left}      # one in a folder stays
    f.write_text("{broken")
    assert cs.load() == []


def test_groups():
    now = time.mktime((2026, 12, 22, 15, 0, 0, 0, 0, -1))
    mk = lambda i, t, f="": {"id": i, "title": i, "folder": f, "t": t, "items": []}      # noqa: E731
    g = ch.groups([mk("a", now - 60), mk("b", now - DAY), mk("c", now - 30 * DAY), mk("d", now, "Maps"), mk("e", now - 9 * DAY, "aim")], now)
    assert [(x["name"], x["folder"], [c["id"] for c in x["chats"]]) for x in g] == [
        ("aim", True, ["e"]), ("Maps", True, ["d"]), ("Today", False, ["a"]), ("Last 7 days", False, ["b"]), ("Older", False, ["c"])]


def _wait(c, pid, chat=""):
    for _ in range(200):
        s = c.get(f"/api/profiles/{pid}/ask?chat={chat}").get_json()
        if not s["pending"]:
            return s
        time.sleep(0.03)
    raise TimeoutError


def test_pages(app, monkeypatch):
    c = setup_admin(app)
    pid = add_profile(c)
    store, sr = app.extensions["nexus"]["store"], app.extensions["nexus"]["stats"]
    asked, go = [], threading.Event()
    go.set()

    class LLM:
        model = "m"
        context_tokens = 16384

        def tool_turn(self, system, messages, tools, allow=True, typing=None):
            asked.append(messages[0]["content"])
            typing("Half of the ")
            go.wait(5)
            return {"text": f"Answer {len(asked)}", "calls": []}
    monkeypatch.setattr(sr, "_llm", lambda p, choice=None: (LLM(), store.build_config(p)))
    ask = lambda q, chat="": c.post(f"/api/profiles/{pid}/ask", json={"question": q, "chat": chat}).get_json()      # noqa: E731
    one = ask("How do I hold B?")["chat"]
    assert _wait(c, pid, one)["items"][0]["a"] == "Answer 1"
    two = ask("Which sens?")["chat"]
    _wait(c, pid, two)
    assert two != one and "hold B" not in asked[1]                                        # another topic: the first one isn't in it
    assert ask("And on eco?", one)["chat"] == one
    assert [i["q"] for i in _wait(c, pid, one)["items"]] == ["How do I hold B?", "And on eco?"] and "How do I hold B?" in asked[2]
    # the page: a new chat unless one is opened; the letter only on the empty page
    page = c.get(f"/profiles/{pid}/ask").get_data(as_text=True)
    assert "Your week from the coach" in page and "Answer 1" not in page and page.count('class="crow ') == 2
    page = c.get(f"/profiles/{pid}/ask?c={one}").get_data(as_text=True)
    assert "Answer 1" in page and "Answer 2" not in page and "Your week from the coach" not in page
    # while it writes: only the text so far, and only in its own chat
    go.clear()
    three = ask("Slow one")["chat"]
    for _ in range(100):
        s = c.get(f"/api/profiles/{pid}/ask?chat={three}").get_json()
        if s["text"]:
            break
        time.sleep(0.02)
    assert s["text"] == "Half of the" and s["items"] is None and s["pending"]
    s = c.get(f"/api/profiles/{pid}/ask?chat={one}").get_json()
    assert not s["pending"] and len(s["items"]) == 2 and c.post(f"/api/profiles/{pid}/ask", json={"question": "x", "chat": one}).status_code == 409
    assert "The coach is answering" in c.get(f"/profiles/{pid}/ask?c={one}").get_data(as_text=True)
    go.set()
    _wait(c, pid, three)
    # rename, folder, delete
    url = f"/profiles/{pid}/ask/chat/"
    assert c.post(url + one, data={"title": "B site", "folder": "Defence", "open": one}, headers=H).location.endswith(f"/ask?c={one}")
    page = c.get(f"/profiles/{pid}/ask?c={one}").get_data(as_text=True)
    assert "B site" in page and '<span translate="no">Defence</span>' in page
    assert c.post(url + one, data={"act": "delete", "open": one}, headers=H).location.endswith("/ask")
    assert c.get(f"/profiles/{pid}/ask?c={one}").status_code == 302 and c.post(url + one, data={"act": "delete"}, headers=H).status_code == 404
    # everyone has their own
    other = make_user(app, c, "burn")
    assert other.post(url + two, data={"act": "delete"}, headers=H).status_code == 404 and len(ch.Chats(store.profile_dir(pid) / "stats" / f"ask-u{store.user_by_name('manuel').id}.json").load()) == 2
