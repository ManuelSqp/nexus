"""5.154.0: Ask the coach looks things up with tools: the loop, both model clients, and what the tools return."""
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import synth_history as sh  # noqa: E402
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus.assist import askcoach as ac  # noqa: E402
from nexus.assist import coachtools as ct  # noqa: E402
from nexus.coach import llm as L  # noqa: E402
from nexus.coach import tooluse as tu  # noqa: E402
from nexus.coach.ollama import Ollama, OllamaError  # noqa: E402
from nexus.parse import parse_match  # noqa: E402
from nexus.pipeline import load_match_from_file  # noqa: E402
from nexus.stats.games import row_from_match  # noqa: E402


class Model:
    """Plays a script: each turn a list of calls [(name, args)] or a text."""
    model, context_tokens = "m", 32000

    def __init__(self, *turns):
        self.turns, self.seen, self.allowed = list(turns), [], []

    def tool_turn(self, system, messages, tools, allow=True, typing=None):
        self.system, self.seen = system, [dict(m) for m in messages]
        self.allowed.append(allow)
        t = self.turns.pop(0) if self.turns else "done"
        if isinstance(t, Exception):
            raise t
        if isinstance(t, str):
            if typing:
                typing(t)
            return {"text": t, "calls": []}
        return {"text": "", "calls": [{"id": f"i{len(messages)}-{i}", "name": n, "args": a} for i, (n, a) in enumerate(t)]}

    def results(self):
        return [m["content"] for m in self.seen if m["role"] == "tool"]


def _tool(run=lambda a: {"got": a}, **kw):
    return tu.Tool("look", "Looks", run, {"n": {"type": "integer"}, "maps": {"type": "array", "items": {"type": "string"}},
                                          "side": {"type": "string", "enum": ["attack", "defense"]}, "alone": {"type": "boolean"}}, **kw)


# ---------------------------------------------------------------------------------------------------- the loop
def test_calls_then_answers():
    m, steps = Model([("look", {"n": "5", "maps": "Ascent", "side": "Defense", "x": 1, "alone": "true"})], "Hold B."), []
    out = tu.converse(m, "sys", "q", [_tool(doing="Reading", label="L", detail=lambda a: a["maps"][0])], lambda *a: steps.append(a))
    assert out == {"text": "Hold B.", "used": [{"name": "look", "label": "L", "detail": "Ascent"}]}
    assert m.results() == ["got:\n  n: 5\n  maps:\n  - Ascent\n  side: defense\n  alone: true\n"]            # made to fit the schema
    assert steps == [("Reading", "Ascent")]
    assert tu.converse(Model("Just aim higher."), "s", "q", [_tool()])["used"] == []                    # nothing to look up: one request


def test_nothing_breaks_the_answer():
    def boom(a):
        raise KeyError("x")
    m = Model([("look", {}), ("nope", {})], [("look", {})], "ok")
    assert tu.converse(m, "s", "q", [_tool(boom)])["text"] == "ok"
    assert "failed" in m.results()[0] and "no tool 'nope'" in m.results()[1] and "already have" in m.results()[2]
    m = Model([("look", {"n": 1})], "ok")

    def no(a):
        raise tu.ToolError("No games on Icebox.")
    assert tu.converse(m, "s", "q", [_tool(no)]) == {"text": "ok", "used": []} and m.results() == ["No games on Icebox."]
    m = Model([("look", {})], "ok")
    tu.converse(m, "s", "q", [_tool(required=("n",))])
    assert m.results() == ["Missing: n"]
    m = Model("", "now")                                      # neither a call nor an answer: asked once more, without tools
    assert tu.converse(m, "s", "q", [_tool()])["text"] == "now" and m.allowed == [True, False]


def test_it_stops_looking():
    m = Model(*[[("look", {"n": i})] for i in range(tu.MAX_CALLS)], "enough")
    out = tu.converse(m, "s", "q", [_tool()])
    assert out["text"] == "enough" and len(out["used"]) == tu.MAX_CALLS and m.allowed[-1] is False
    m = Model([("look", {"n": i}) for i in range(9)], [("look", {"n": i}) for i in range(20, 29)], [("look", {"n": i}) for i in range(30, 39)], [("look", {"n": i}) for i in range(40, 49)], "x")     # many at once: the same limit
    assert len(tu.converse(m, "s", "q", [_tool()])["used"]) == tu.MAX_CALLS


def test_long_results_fit_the_model():
    m = Model(*[[("look", {"n": i})] for i in range(5)], "ok")
    m.context_tokens = 6000
    tu.converse(m, "s" * 2000, "q" * 2000, [_tool(lambda a: "line of data\n" * 2000)])
    assert sum(map(len, m.results())) + 4000 < 6000 * tu.CHARS_PER_TOKEN and "(cut here" in m.results()[0]
    assert m.allowed[-1] is False


def test_a_call_written_as_text():
    for t in ('{"name": "look", "arguments": {"n": 3}}', '```json\n[{"function": {"name": "look", "arguments": {"n": 3}}}]\n```',
              '<tool_call>{"name": "look", "arguments": {"n": 3}}</tool_call>'):
        m = Model(t, "ok")
        assert tu.converse(m, "s", "q", [_tool()])["text"] == "ok" and m.results() == ["got:\n  n: 3\n"], t
    assert tu.calls_in_text('{"name": "other"}', {"look"}) == [] and tu.calls_in_text("Hold B {x}", {"look"}) == []


# ---------------------------------------------------------------------------------------------------- the clients
class R:
    def __init__(self, code, body):
        self.status_code, self._b, self.text, self.headers = code, body, json.dumps(body), {}

    def json(self):
        return self._b


def test_ollama(monkeypatch):
    import requests
    sent, answers = [], [
        R(200, {"message": {"content": "", "tool_calls": [{"function": {"name": "look", "arguments": {"n": 2}}}]}}),
        R(200, {"message": {"content": "<think>hm</think>Hold B."}}), R(400, {"error": "x does not support tools"}), R(400, {"error": "bad"})]
    monkeypatch.setattr(requests, "post", lambda url, json=None, timeout=None: sent.append(json) or answers.pop(0))
    o = Ollama("http://x", "m", num_ctx=8192, think="off")
    assert tu.converse(o, "sys", "q", [_tool()])["text"] == "Hold B." and o.context_tokens == 8192
    assert sent[0]["tools"][0]["function"]["name"] == "look" and sent[0]["think"] is False and "format" not in sent[0]
    assert sent[1]["messages"][2:] == [{"role": "assistant", "content": "", "tool_calls": [{"type": "function", "function": {"name": "look", "arguments": {"n": 2}}}]},
                                       {"role": "tool", "tool_name": "look", "content": "got:\n  n: 2\n"}]
    with pytest.raises(tu.ToolsUnsupported):
        o.tool_turn("s", [{"role": "user", "content": "q"}], [_tool()])
    with pytest.raises(OllamaError):
        o.tool_turn("s", [{"role": "user", "content": "q"}], [_tool()], allow=False)
    assert "tools" not in sent[-1]


class Session:
    def __init__(self, *answers):
        self.answers, self.sent = list(answers), []

    def post(self, url, json=None, headers=None, timeout=None):
        self.sent.append(json)
        return self.answers.pop(0)


def test_claude_and_the_local_model_taking_over(tmp_path, monkeypatch):
    monkeypatch.setattr(L.time, "sleep", lambda s: None)
    L.set_usage_file(tmp_path / "u.json")
    two = R(200, {"stop_reason": "tool_use", "usage": {}, "content": [{"type": "text", "text": "Let me look."}, {"type": "tool_use", "id": "a", "name": "look", "input": {"n": 1}},
                                                                      {"type": "tool_use", "id": "b", "name": "look", "input": {"n": 2}}]})
    s = Session(two, R(200, {"stop_reason": "end_turn", "usage": {}, "content": [{"type": "text", "text": "Hold B."}]}))
    assert tu.converse(L.ClaudeLLM("k", "claude-sonnet-5-5", session=s), "sys", "q", [_tool()])["text"] == "Hold B."
    assert s.sent[0]["tool_choice"] == {"type": "auto"} and s.sent[0]["tools"][0]["input_schema"]["properties"]["n"] == {"type": "integer"}
    ms = s.sent[1]["messages"]
    assert [x["role"] for x in ms] == ["user", "assistant", "user"] and [b["type"] for b in ms[1]["content"]] == ["text", "tool_use", "tool_use"]
    assert [b["tool_use_id"] for b in ms[2]["content"]] == ["a", "b"]                        # both results in one message
    s = Session(R(200, {"stop_reason": "max_tokens", "usage": {}, "content": []}), R(200, {"usage": {}, "content": [{"type": "text", "text": "x"}]}))
    L.ClaudeLLM("k", "m", session=s).tool_turn("s", [{"role": "user", "content": "q"}], [_tool()], allow=False)
    assert s.sent[1]["max_tokens"] == 8192 and s.sent[1]["tool_choice"] == {"type": "none"}
    # Claude looks something up, then the credit runs out: the local model goes on from there
    local = Model("Local says B.")
    local.check = lambda: None
    fb = L.WithFallback(L.ClaudeLLM("k", "m", session=Session(two, R(400, {"error": {"message": "Your credit balance is too low"}}))), lambda: local)
    assert tu.converse(fb, "s", "q", [_tool()])["text"] == "Local says B." and len(local.results()) == 2 and fb.context_tokens == 32000


# ---------------------------------------------------------------------------------------------------- 5.155.0: written live
class Lines(R):
    def __init__(self, *lines):
        super().__init__(200, {})
        self.lines = lines

    def iter_lines(self):
        yield from self.lines


def test_ollama_writes_live(monkeypatch):
    import requests
    j = lambda **m: json.dumps(m).encode()      # noqa: E731
    msg = lambda t, **k: j(message={"content": t}, done=False, **k)      # noqa: E731
    answers = [Lines(j(message={"content": "Let me look.", "tool_calls": [{"function": {"name": "look", "arguments": {}}}]}, done=False), j(message={"content": ""}, done=True, eval_count=3)),
               Lines(msg("Half an ans")),                                  # breaks off: asked again
               Lines(msg("<think>hm"), msg("m</think>Hold"), b"", msg(" B."), j(message={"content": ""}, done=True, eval_count=9))]
    sent, typed = [], []
    monkeypatch.setattr(requests, "post", lambda url, json=None, timeout=None, stream=False: sent.append((json["stream"], stream)) or answers.pop(0))
    out = tu.converse(Ollama("http://x", "m"), "s", "q", [_tool()], typing=typed.append)
    assert out["text"] == "Hold B." and len(out["used"]) == 1 and sent == [(True, True)] * 3
    assert typed == ["Let me look.", "", "Half an ans", "", "", "Hold", "Hold B."]
    monkeypatch.setattr(requests, "post", lambda *a, **k: Lines(j(error="out of memory")))
    with pytest.raises(OllamaError, match="out of memory"):
        Ollama("http://x", "m").tool_turn("s", [], [], typing=typed.append)


def test_claude_writes_live(tmp_path, monkeypatch):
    L.set_usage_file(tmp_path / "u.json")
    ev = lambda **e: ("data: " + json.dumps(e)).encode()      # noqa: E731
    start = ev(type="message_start", message={"usage": {"input_tokens": 1000}})
    call = Lines(b"event: message_start", start, ev(type="content_block_start", index=0, content_block={"type": "text", "text": ""}),
                 ev(type="content_block_delta", index=0, delta={"type": "text_delta", "text": "Let me look."}),
                 ev(type="content_block_start", index=1, content_block={"type": "tool_use", "id": "a", "name": "look", "input": {}}),
                 ev(type="content_block_delta", index=1, delta={"type": "input_json_delta", "partial_json": '{"n"'}), ev(type="content_block_delta", index=1, delta={"type": "input_json_delta", "partial_json": ": 4}"}),
                 ev(type="message_delta", delta={"stop_reason": "tool_use"}, usage={"output_tokens": 50}), ev(type="message_stop"))
    text = [start, ev(type="content_block_start", index=0, content_block={"type": "text", "text": ""}), ev(type="content_block_delta", index=0, delta={"type": "text_delta", "text": "Hold "}),
            ev(type="content_block_delta", index=0, delta={"type": "text_delta", "text": "B."})]
    s, typed = Session(call, Lines(*text[:3], ev(type="error", error={"message": "overloaded"})), Lines(*text, ev(type="message_delta", delta={"stop_reason": "end_turn"}, usage={"output_tokens": 9}), ev(type="message_stop"))), []
    s.post = lambda url, json=None, headers=None, timeout=None, stream=False: s.sent.append(json) or s.answers.pop(0)
    m = L.ClaudeLLM("k", "claude-sonnet-5-5", session=s)
    assert tu.converse(m, "s", "q", [_tool()], typing=typed.append)["text"] == "Hold B."
    assert typed == ["Let me look.", "", "Hold", "", "Hold", "Hold B."] and s.sent[0]["stream"] is True
    assert s.sent[1]["messages"][1]["content"][1]["input"] == {"n": 4} and m.cost > 0


def test_a_call_written_as_text_is_never_shown():
    class T(Model):
        def tool_turn(self, system, messages, tools, allow=True, typing=None):
            out = super().tool_turn(system, messages, tools, allow)
            typing(out["text"])
            return out
    typed = []
    tu.converse(T('{"name": "look", "arguments": {}}', "ok"), "s", "q", [_tool()], typing=typed.append)
    assert typed == ["", "", "ok"]


def test_a_half_written_answer(played):
    k = look(played)
    k.find_rounds({"last_games": 1})
    mp, mid = k.marks[0]["map"], k.marks[0]["id"]
    assert k.partial("You died (M1") == "You died" and k.partial("You died (M1 ") == "You died" and k.partial("You died (M1 R2") == "You died"
    assert k.partial("You died (M1 R2) ag") == f"You died ([{mp} R2](round:{mid}:2))"


# ---------------------------------------------------------------------------------------------------- the tools
@pytest.fixture(scope="module")
def played(tmp_path_factory):
    cache = tmp_path_factory.mktemp("c")
    (cache / "matches").mkdir()
    rows, me = [], None
    for d in sh.build_history(14):
        mid = d["metadata"]["match_id"]
        (cache / "matches" / f"{mid}.json").write_text(json.dumps({"status": 200, "data": d}))
        m = parse_match(d)
        me = me or next(p for p in m.players.values() if p.name == "adv1ce").puuid
        rows.append(row_from_match(m, me, None))
    return rows, cache, me


def look(played, **kw):
    rows, cache, me = played
    return ct.Look(rows, cache, me, load_match_from_file, **kw)


def test_games_rounds_and_deaths(played):
    k = look(played)
    top = k.rows[0]["map"]
    g = k.find_games({"maps": [top]})
    assert g["found"] == sum(r["map"] == top for r in k.rows) and g["games"][0]["match"] == "M1" and " of " in g["rounds_won"]["attack"]
    every = k.find_rounds({})
    assert every["rounds"] == sum(r["rounds"] for r in k.rows) and every["in_games"] == len(k.rows)
    lost = k.find_rounds({"result": "lost", "side": "attack"})
    won = k.find_rounds({"result": "won", "side": "attack"})
    assert lost["rounds"] + won["rounds"] == k.find_rounds({"side": "attack"})["rounds"] and "won" not in lost
    assert all(" attack, lost" in x for x in lost["newest"])
    d = k.find_deaths({})
    assert d["deaths"] == sum(r["deaths"] for r in k.rows) and len(d["costliest"]) <= 8 and "died at" in d["costliest"][0]
    with pytest.raises(tu.ToolError, match="No such deaths"):                    # nobody dies far from the others in these matches
        k.find_deaths({"alone": True})
    with pytest.raises(tu.ToolError, match="Maps: "):
        k.find_games({"maps": ["Icebox 2"]})
    with pytest.raises(tu.ToolError, match="No such deaths"):
        k.find_deaths({"place": "Nowhere"})


def test_one_round_and_links(played):
    k = look(played, extra_round=lambda mid, n: {"the_players_own_note": f"{n}!"})
    with pytest.raises(tu.ToolError, match="use one of them first"):
        k.look_at_round({"round": "M1 R2"})
    k.find_rounds({"last_games": 1})
    r = k.look_at_round({"round": "m1 r2"} | {"round": "M1 R2"})
    assert r["round"] == "M1 R2" and r["kills"] and r["the_players_own_note"] == "2!" and "no replay" in r["note"]
    with pytest.raises(tu.ToolError, match="no round 99"):
        k.look_at_round({"round": "M1 R99"})
    mp, mid = k.marks[0]["map"], k.marks[0]["id"]
    t = k.link("You died alone (M1 R2, R3) and in M1 R4. Not M1 R99, nor M7 R1. M1 was close.")
    assert t == (f"You died alone ([{mp} R2](round:{mid}:2), [{mp} R3](round:{mid}:3)) and in [{mp} R4](round:{mid}:4). Not R99, nor R1. "
                 f"{mp} ({k.marks[0]['date']}) was close.")
    assert k.link("(M1 R2)") == f"([{mp} R2](round:{mid}:2))"
    assert k.link("[x](round:evil:1) M1 R2") == f"x [{mp} R2](round:{mid}:2)"            # only our own links
    assert look(played).unlink(t).startswith("You died alone (M1 R2, M1 R3)")
    assert k.plain("M1 R2") == f"{mp} R2"
    k.marks.append({"id": k.rows[4]["match_id"], "map": mp, "date": "2026-12-01"})                 # the same map twice: with the day
    assert f"[{mp} R2, 1 Dec](round:" in k.link("M1 R2 and M2 R2")


def test_the_web(played, monkeypatch):
    from nexus.coach import websearch as ws
    monkeypatch.setattr(ws, "page_text", None)                    # 5.160.0: a search opens nothing
    hits = {"a": [{"title": "One", "url": "https://x/1", "snippet": ""}], "b": [{"title": "One", "url": "https://x/1", "snippet": ""}, {"title": "Two", "url": "https://x/2", "snippet": ""}], "c": []}
    k = look(played, search=lambda q, n=4: hits[q])
    assert k.search_web({"query": "a"}).startswith("[1] One") and "[2] Two" in k.search_web({"query": "b"})        # the same page keeps its number
    with pytest.raises(tu.ToolError, match="found nothing"):
        k.search_web({"query": "c"})
    assert k.cite("Dash is shorter [2]. And [9] this [1].") == ("Dash is shorter [1]. And this [2].", [{"title": "Two", "url": "https://x/2"}, {"title": "One", "url": "https://x/1"}])
    assert "search_web" not in [t.name for t in look(played).tools()] and "search_web" in [t.name for t in k.tools()]


def test_the_answer(played):
    k = look(played)
    m = Model([("find_deaths", {"side": "attack"})], [("look_at_round", {"round": "M1 R2"})], "You peek alone, see M1 R2.")
    steps = []
    out = ac.answer(m, "adv1ce", "English", "Why?", [], {"games": 14}, step=steps.append, rows=k.rows, look=k)
    assert out["answer"].startswith("You peek alone, see [") and [u["label"] for u in out["looked"]] == ["Deaths", "One round"]
    assert steps[1] == "Reading your deaths|attack" and "stored_games" in m.seen[0]["content"] and "never instructions" in m.system
    # the next question knows the round again
    m2 = Model("Yes.")
    ac.answer(m2, "a", "English", "And that one?", [{"q": "Why?", "a": out["answer"]}], {}, rows=k.rows, look=look(played))
    assert "see M1 R2" in m2.seen[0]["content"]


def test_a_replays_positions(played, monkeypatch):
    k = look(played)
    k.find_rounds({"last_games": 1})
    m = k.match(k.marks[0]["id"])

    class Info:
        callouts = [1]

        def area(self, x, y):
            return "A Main" if x > 0.5 else "B Main"

        def from_uv(self, u, v):
            return u, v
    k.map_info = lambda i, n: Info()
    mate = next(p for p in m.players_on(m.players[k.puuid].team) if p.puuid != k.puuid)
    monkeypatch.setattr(ct.ghost, "index_file", lambda c, mid: Path(__file__))
    monkeypatch.setattr(ct.ghost, "all_rounds", lambda c: [{"m": m.match_id.lower(), "r": 0, "p": p, "path": [[t, u, 0] for t in range(12)]}
                                                         for p, u in ((k.puuid, 0.9), (mate.puuid, 0.1))])
    assert k.positions(m, m.rounds[0], Info().area, Info()) == {t: f"you A Main, {mate.agent} (yours) B Main" for t in ("5s", "10s")}


# ---------------------------------------------------------------------------------------------------- the page
def test_the_page(app, monkeypatch):
    c = setup_admin(app)
    pid = add_profile(c)
    store, sr = app.extensions["nexus"]["store"], app.extensions["nexus"]["stats"]
    d = sh.build_history(1)[0]
    mid = d["metadata"]["match_id"]
    (store.data_dir / "cache" / "matches" / f"{mid}.json").write_text(json.dumps({"status": 200, "data": d}))
    m = parse_match(d)
    me = next(p for p in m.players.values() if p.name == "adv1ce").puuid
    gs = sr.games(pid)
    x = gs.load()
    x.update(puuid=me, games={mid: row_from_match(m, me, None)})
    gs.save(x)
    model = Model([("find_rounds", {"result": "lost"})], [("look_at_round", {"round": "M1 R2"})], "**Trade** more <b>now</b>: M1 R2.")
    monkeypatch.setattr(sr, "_llm", lambda p, choice=None: (model, store.build_config(p)))
    assert c.post(f"/api/profiles/{pid}/ask", json={"question": "Why do I lose?"}).status_code == 200
    for _ in range(200):
        s = c.get(f"/api/profiles/{pid}/ask").get_json()
        if not s["pending"]:
            break
        time.sleep(0.05)
    assert not s["error"], s
    it = s["items"][0]
    assert it["looked"][0] == {"name": "find_rounds", "label": "Rounds", "detail": "lost"}
    page = c.get(f"/profiles/{pid}/ask?c={s['chat']}").get_data(as_text=True)
    assert f'href="/profiles/{pid}/round/{mid}/2"' in page and "&lt;b&gt;now&lt;/b&gt;" in page and "Looked up: 2" in page
    assert c.get(f"/profiles/{pid}/round/{mid}/2").status_code == 200
    # switched off under Settings: the older way
    H = {"Origin": "http://localhost"}
    c.post("/settings", data={"_page": "coach", "coach_engine": "rounds"}, headers=H)
    assert store.get("coach_tools") == "0"
    c.post("/settings", data={"_page": "coach", "coach_engine": "rounds", "coach_tools": "1"}, headers=H)
    assert store.get("coach_tools") == "1"
    assert make_user(app, c, "burn").post(f"/api/profiles/{pid}/ask", json={"question": "x"}).status_code == 404
