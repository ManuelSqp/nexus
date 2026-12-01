"""5.3: the agent quiz: answers against each agent's profile, within your agent roles, with your games."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import agentquiz as aq  # noqa: E402
from nexus.stats import roles  # noqa: E402


def answer_like(trait):
    return {q["id"]: max(range(len(q["a"])), key=lambda i: q["a"][i][1].get(trait, 0)) for q in aq.QUESTIONS}


def test_profiles_and_scores():
    roles.load(None)
    assert set(aq.TRAITS) <= set(roles.FALLBACK) and all(set(t) <= set(aq.T) for t in aq.TRAITS.values())
    assert len(aq.QUESTIONS) >= 12 and all(set(w) <= set(aq.T) for q in aq.QUESTIONS for _a, w in q["a"])
    s = aq.scores(answer_like("hold"))
    assert roles.role_of(max(s, key=s.get)) == "Sentinel"
    s = aq.scores(answer_like("smokes_far"))
    assert roles.role_of(max(s, key=s.get)) == "Controller"
    s = aq.scores(answer_like("aggro"))
    assert roles.role_of(max(s, key=s.get)) == "Duelist" and max(s.values()) == 100
    res = aq.result(answer_like("aggro"), ["Duelist"], {"Jett": {"n": 30, "wr": 0.6}})
    assert res["classes"] == ["Duelist"] and set(res["by_class"]) == {"Duelist"}
    jett = next(r for r in res["by_class"]["Duelist"] if r["agent"] == "Jett")
    assert jett["games"] == 30 and jett["score"] == round(0.8 * jett["quiz"] + 20)
    assert aq.wants({"first": [0, 3]})["aggro"] == 1.5 and aq.why("Jett", answer_like("aggro"))
    assert sorted(aq.order("x")) == sorted(aq.BY_ID) and aq.order("x") != aq.order("y")
    assert "I did the agent quiz as Entry" in aq.coach_question(res, "Entry")


def test_agent_quiz_page(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    tid = store.create_team(store.user_by_name("manuel").id, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "roles": ["Entry"], "classes": ["Duelist"]}])
    url = f"/profiles/{pid}/agent-quiz"
    page = c.get(url).data.decode()
    assert "Start the quiz" in page and "your agent roles (Duelist)" in page
    c.post(url, data={"act": "start"})
    for _ in aq.QUESTIONS:
        qid = re.search(r'name="q" value="([^"]+)"', c.get(url).data.decode()).group(1)
        c.post(url, data={"act": "answer", "q": qid, "a": ["0", "1"]})
    page = c.get(url).data.decode()
    assert 'id="result"' in page and "<h3 style=\"margin:0 0 4px\">Duelist</h3>" in page and "Initiator</h3>" not in page
    assert "Ask the coach about it" in page and "Which agent?" in page
    sr = app.extensions["nexus"]["stats"]
    saved = json.loads((sr.games(pid).path.parent / "agent_quiz.json").read_text())
    assert len(saved["answers"]) == len(aq.QUESTIONS) and "run" not in saved
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 3, 0)
