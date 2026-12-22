"""5.158.0: the coach prepares strats as drafts; only Save writes them down."""
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import synth  # noqa: E402
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus.assist import chats as ch  # noqa: E402
from nexus.assist import drafts as dr  # noqa: E402
from nexus.coach.tooluse import ToolError  # noqa: E402

H = {"Origin": "http://localhost"}
PLACES = {"A Main": (100, 500), "A Site": (100, 200), "B Main": (900, 500), "B Site": (900, 200), "Mid Top": (500, 300)}
AGENTS = {"Omen": {"Dark Cover": "Ability2", "Paranoia": "Grenade"}, "Jett": {"Tailwind": "Ability2"}, "Sova": {}, "KAY/O": {}, "Killjoy": {}, "Skye": {}}
SPEC = {"name": "B fast", "map": "Testmap", "side": "attack", "kind": "execute", "steps": [
    {"name": "Setup", "call": "Quiet", "players": [{"agent": "omen", "place": "the B Main"}, {"agent": "Jett", "place": "Main B"}, {"agent": "Sova", "place": "Mid top"}]},
    {"name": "Go", "call": "Smoke, go go", "players": [{"agent": "Jett", "place": "B Site"}], "utility": [{"agent": "Omen", "ability": "dark cover", "place": "B Site"}]}],
    "jobs": [{"agent": "Jett", "job": "Dash in after the smoke"}, {"agent": "Nobody", "job": "x"}], "notes": "If it fails, fall back."}


def _tool(d, strats=()):
    return dr.strat_tool(d, ["Testmap", "Bind"], lambda m: PLACES if m == "Testmap" else {}, AGENTS, lambda: list(strats), lambda a, s: "Dark Cover")


def test_the_board():
    d = dr.Drafts()
    assert "Nothing is saved yet" in _tool(d).run(json.loads(json.dumps(SPEC)))
    x = d.items[0]
    assert (x["kind"], x["title"], x["status"]) == ("strat", "B fast", "open")
    one, two = x["data"]["board"]["steps"]
    at = lambda st: {i["a"]: (i["x"], i["y"]) for i in st["items"] if i["t"] == "agent"}      # noqa: E731
    assert abs(at(one)["Omen"][0] - 900) <= 40 and at(one)["Omen"] != at(one)["Jett"] and at(one)["Sova"] == (500, 300)          # two at one place don't overlap
    assert at(two)["Jett"] == (900, 200) and at(two)["Sova"] == (500, 300) and "Omen" in at(two)                             # who isn't named stays
    assert {i["k"] for i in one["items"]} == {i["k"] for i in two["items"] if i["t"] == "agent"}                                # so the playback moves them
    ab = next(i for i in two["items"] if i["t"] == "ab")
    assert (ab["a"], ab["s"]) == ("Omen", "Ability2") and x["data"]["board"]["jobs"] == {"Jett": "Dash in after the smoke"} and x["data"]["board"]["kind"] == "execute"
    assert x["show"]["steps"][1]["who"] == ["Omen: B Main", "Jett: B Site", "Sova: Mid Top"] and x["show"]["steps"][1]["util"] == ["Omen Dark Cover: B Site"]
    from nexus.web.strats import clean_board
    assert clean_board(x["data"]["board"])["steps"][1]["items"] == two["items"]                                                # every field survives the board's own check


def test_what_the_model_has_to_correct():
    def err(**kw):
        with pytest.raises(ToolError) as e:
            _tool(dr.Drafts(), [{"id": 1, "name": "A split", "map": "Testmap", "side": "attack", "data": {}}]).run({**json.loads(json.dumps(SPEC)), **kw})
        return str(e.value)
    st = lambda *p, u=(): [{"name": "x", "players": [{"agent": a, "place": b} for a, b in p], "utility": list(u)}]      # noqa: E731
    assert "Unknown places: CT, Main. Use only these: A Main" in err(steps=st(("Omen", "CT"), ("Jett", "Main")))                    # "Main" is A or B: it has to say
    assert "no agent 'Gandalf'" in err(steps=st(("Gandalf", "A Main"))) and "Omen has no ability 'Wall'" in err(steps=st(("Omen", "A Main"), u=[{"agent": "Omen", "ability": "Wall", "place": "A Site"}]))
    assert "a team has five" in err(steps=st(*[(a, "A Main") for a in AGENTS])) and "Nobody is on the board" in err(steps=st())
    assert "Maps: Testmap, Bind" in err(map="Icebox") and "no map data" in err(map="Bind") and "already a strat" in err(name="a split")
    assert "There are: A split" in err(changes="nope")


def test_changing_a_strat():
    d = dr.Drafts()
    old = {"id": 7, "name": "B fast", "map": "Testmap", "side": "attack", "updated_at": "t1", "data": {"steps": [{"name": "Setup", "call": "Go", "items": [
        {"t": "agent", "a": "Omen", "x": 1, "y": 1, "c": "us"}, {"t": "agent", "a": "Jett", "x": 1, "y": 1, "c": "them"}, {"t": "text", "s": "x", "x": 1, "y": 1}, {"t": "ab", "a": "Omen"}]}], "notes": "old"}}
    _tool(d, [old]).run({**json.loads(json.dumps(SPEC)), "changes": "b FAST", "side": "defense"})
    x = d.items[0]
    assert x["data"]["sid"] == 7 and x["data"]["was"] == "t1" and x["data"]["side"] == "attack"
    assert any("call “Go” → “Quiet”" in c for c in x["show"]["changes"]) and "~ notes changed" in x["show"]["changes"] and len(x["show"]["old"][0]["agents"]) == 1


def test_for_the_model_and_newer_versions(tmp_path):
    d = dr.Drafts()
    _tool(d).run(json.loads(json.dumps(SPEC)))
    _tool(d).run(json.loads(json.dumps(SPEC)))                                   # drawn twice in one answer: the last one counts
    assert len(d.items) == 1
    cs = ch.Chats(tmp_path / "x.json")
    c = cs.start("Strat?")
    cs.add(c, {"q": "Strat?", "a": "Here", "t": 1, "drafts": d.items})
    did = d.items[0]["id"]
    assert "not saved yet" in dr.for_model(cs.get(c)["items"][0]) and "B fast" in dr.for_model(cs.get(c)["items"][0])
    new = json.loads(json.dumps(d.items))
    new[0]["id"] = "n"
    cs.add(c, {"q": "Slower", "a": "Here", "t": 2, "drafts": new})
    assert cs.draft(c, did)["status"] == "replaced" and dr.for_model(cs.get(c)["items"][0]) == ""
    assert cs.mark_draft(c, "n", "saved", "/x")["url"] == "/x" and "saved it" in dr.for_model(cs.get(c)["items"][1]) and cs.mark_draft(c, "zz", "saved") is None


def _ask(c, pid, q, chat=""):
    cid = c.post(f"/api/profiles/{pid}/ask", json={"question": q, "chat": chat}).get_json()["chat"]
    for _ in range(200):
        s = c.get(f"/api/profiles/{pid}/ask?chat={cid}").get_json()
        if not s["pending"]:
            assert not s["error"], s
            return cid, s["items"][-1]
        time.sleep(0.03)
    raise TimeoutError


def test_in_the_chat(app, monkeypatch):
    c = setup_admin(app)
    ext = app.extensions["nexus"]
    store, sr = ext["store"], ext["stats"]
    uid = store.user_by_name("manuel").id
    synth.write_agent_cache(store.data_dir / "cache")
    pid = add_profile(c)
    tid = store.create_team(uid, "Reds")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "user_id": uid}], maps=["Testmap"])
    seen, script = [], []

    class LLM:
        model, context_tokens = "m", 60000

        def tool_turn(self, system, messages, tools, allow=True, typing=None):
            seen.append((system, messages, [t.name for t in tools]))
            t = script.pop(0)
            return {"text": t, "calls": []} if isinstance(t, str) else {"text": "", "calls": [{"id": "a", "name": "draft_strat", "args": t}]}
    monkeypatch.setattr(sr, "_llm", lambda p, choice=None: (LLM(), store.build_config(p)))
    script[:] = [SPEC, "It fits because."]
    cid, it = _ask(c, pid, "Make us a B strat")
    assert "draft_strat" in seen[0][2] and "You only prepare" in seen[0][0] and "Unknown places" not in seen[1][1][-1]["content"], seen[1][1][-1]
    assert "drafts" in it, seen[1][1][-1]["content"]
    assert it["looked"] == [] and store.strats(tid) == [] and 'class="draft d-open"' in it["drafts"] and "Discard" in it["drafts"]                # shown, not saved
    d = ch.Chats(store.profile_dir(pid) / "stats" / f"ask-u{uid}.json").get(cid)["items"][0]["drafts"][0]
    page = c.get(f"/profiles/{pid}/ask?c={cid}").get_data(as_text=True)
    assert "“Smoke, go go”" in page and "Omen Dark Cover: B Site" in page
    url = f"/profiles/{pid}/ask/draft/{cid}/{d['id']}"
    assert make_user(app, c, "burn").post(url, data={"act": "save"}, headers=H).status_code == 404                          # someone else's chat
    r = c.post(url, data={"act": "save"}, headers={**H, "X-Requested-With": "fetch"})
    s = store.strats(tid)
    assert r.status_code == 200 and "Saved" in r.get_json()["html"] and len(s) == 1 and s[0]["name"] == "B fast" and s[0]["map"] == "Testmap"
    c.post(url, data={"act": "save"}, headers=H)
    assert len(store.strats(tid)) == 1                                                                                      # twice: once
    assert c.get(f"/teams/{tid}/strats/{s[0]['id']}").status_code == 200
    # a new version of it, but someone edits it first: not overwritten
    script[:] = [{**SPEC, "changes": "B fast", "notes": "Slower"}, "Slower now."]
    cid, it = _ask(c, pid, "Make it slower", cid)
    assert "the player saved it" in seen[2][1][0]["content"] and "What changes" in it["drafts"]
    d2 = ch.Chats(store.profile_dir(pid) / "stats" / f"ask-u{uid}.json").get(cid)["items"][1]["drafts"][0]
    url2 = f"/profiles/{pid}/ask/draft/{cid}/{d2['id']}"
    real = store.strat(s[0]["id"])["updated_at"]
    store._exec("UPDATE strats SET updated_at = ? WHERE id = ?", ("2030-01-01T00:00:00+00:00", s[0]["id"]))
    r = c.post(url2, data={"act": "save"}, headers={**H, "X-Requested-With": "fetch"})
    assert r.status_code == 409 and "Someone changed this strat" in r.get_json()["html"] and store.strat(s[0]["id"])["data"]["notes"] != "Slower"
    store._exec("UPDATE strats SET updated_at = ? WHERE id = ?", (real, s[0]["id"]))
    c.post(url2, data={"act": "save"}, headers=H)
    assert store.strat(s[0]["id"])["data"]["notes"] == "Slower" and len(store.strat_versions(s[0]["id"])) == 1             # the one before is under History
    # a spectator, or no team: nothing to prepare
    from nexus.web import coachdrafts
    monkeypatch.setattr(store, "team_role", lambda t, u: "spectator")
    script[:] = ["Fine."]
    _ask(c, pid, "Again")
    assert not {"draft_strat", "draft_for_team"} & set(seen[-1][2]) and "draft_training" in seen[-1][2]
    with app.test_request_context():
        assert coachdrafts.save(app, store, uid, d2)[1] == "You can't change this team any more."
    c.post(url2, data={"act": "nope"}, headers=H)


def test_the_other_drafts():
    d = dr.Drafts()
    t = dr.team_tool(d, ["Ascent", "Bind"], lambda: [{"id": 3, "name": "A split", "map": "Ascent"}], lambda: [("2026-12-24", "Thu 24.12.")], {"rounds": "In the round", "money": "Money"})
    t.run({"kind": "rule", "text": "Nobody peeks alone.", "category": "rounds"})
    t.run({"kind": "open_question", "text": "Who smokes?", "map": "ascent", "strat": "a split"})
    t.run({"kind": "poll", "text": "Thursday 20:00?", "options": ["Yes", "Yes", "No"], "open_days": 5})
    t.run({"kind": "practice_item", "text": "Retakes", "day": "Thursday", "minutes": 500, "detail": "3v3"})
    assert [(x["kind"], x["data"]) for x in d.items] == [
        ("rule", {"cat": "rounds", "text": "Nobody peeks alone."}), ("question", {"map": "Ascent", "text": "Who smokes?", "sid": 3}),
        ("poll", {"q": "Thursday 20:00?", "options": ["Yes", "No"], "days": 3}), ("practice", {"day": "2026-12-24", "title": "Retakes", "detail": "3v3", "minutes": 120})]
    for a, msg in (({"kind": "open_question", "text": "x"}, "belongs to a map"), ({"kind": "poll", "text": "x", "options": ["a"]}, "at least two"), ({"kind": "practice_item", "text": "x", "day": "Mon"}, "Thu 24.12.")):
        with pytest.raises(ToolError, match=msg):
            t.run(a)
    from nexus.stats import nextfocus, trainer
    t = dr.training_tool(d, nextfocus.FOCUS, trainer.SKILLS)
    t.run({"kind": "focus", "focus": "isolated"})
    t.run({"kind": "aim_session", "skills": ["flicks", "nope", "micro"], "minutes": 3})
    assert d.items[-2]["data"] == {"key": "isolated"} and d.items[-1]["data"] == {"skills": ["flicks", "micro"], "minutes": 10}
    for a in ({"kind": "focus"}, {"kind": "aim_session"}):
        with pytest.raises(ToolError, match="Which"):
            t.run(a)


def test_saving_the_other_drafts(app, monkeypatch):
    from flask import g
    from nexus import docstore
    from nexus.stats import nextfocus as nf
    from nexus.web import coachdrafts
    c = setup_admin(app)
    ext = app.extensions["nexus"]
    store, sr = ext["store"], ext["stats"]
    uid = store.user_by_name("manuel").id
    pid = add_profile(c)
    tid = store.create_team(uid, "Reds")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "user_id": uid}], maps=["Ascent"])
    c.get(f"/teams/{tid}/practice")
    day = ext["plan_days"](store.team(tid))[0][0]

    def save(kind, **data):
        with app.test_request_context(method="POST"):
            g.user = store.user(uid)
            return coachdrafts.save(app, store, uid, {"kind": kind, "data": {"tid": tid, **data}}, pid)
    assert save("rule", cat="rounds", text="Nobody peeks alone.") == (f"/teams/{tid}/rules", "")
    assert ext["team_rules_of"](tid)[0]["in"] is True                                             # the owner's rule counts at once
    assert save("question", map="Ascent", text="Who smokes?", sid=None)[0].endswith("questions?map=Ascent")
    assert docstore.read(sr.team_dir(tid) / "questions.json", {})["asked"][0]["text"] == "Who smokes?"
    assert save("poll", q="Thu?", options=["Yes", "No"], days=3) == (f"/teams/{tid}/polls", "") and "Thu?" in c.get(f"/teams/{tid}/polls").get_data(as_text=True)
    assert save("poll", q="", options=[], days=3)[1].startswith("A poll needs")
    assert save("practice", day=day, title="Retakes", detail="", minutes=15) == (f"/teams/{tid}/practice", "") and "Retakes" in c.get(f"/teams/{tid}/practice").get_data(as_text=True)
    assert save("practice", day="1999-01-01", title="x", detail="", minutes=1)[1] == "unknown day"
    url = save("aim", skills=["flicks", "micro"], minutes=20)[0]
    assert url.startswith(f"/profiles/{pid}/trainer?") and c.get(url).status_code == 200
    assert save("focus", key="isolated")[1].startswith("That doesn't happen")
    monkeypatch.setattr(nf, "choose", lambda *a: True)
    assert save("focus", key="isolated") == (f"/profiles/{pid}/experiments", "") and save("nonsense")[1]
    # the pages' own forms still do the same
    c.post(f"/teams/{tid}/rules", data={"act": "new", "cat": "money", "text": "Buy together."}, headers=H)
    c.post(f"/teams/{tid}/polls", data={"act": "new", "q": "Fri?", "o": ["Yes", "No"], "days": "1"}, headers=H)
    c.post(f"/teams/{tid}/questions", data={"act": "ask", "map": "Ascent", "text": "Who entries?"}, headers=H)
    r = c.post(f"/api/teams/{tid}/practice", json={"action": "add", "day": day, "title": "Own thing", "minutes": "20"}, headers=H).get_json()
    assert r["ok"] and len(ext["team_rules_of"](tid)) == 2 and "Fri?" in c.get(f"/teams/{tid}/polls").get_data(as_text=True)
    assert len(docstore.read(sr.team_dir(tid) / "questions.json", {})["asked"]) == 2 and "Own thing" in c.get(f"/teams/{tid}/practice").get_data(as_text=True)
