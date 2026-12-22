"""5.145.0: quiz questions you got wrong come back after 2, 5 and 14 days (stats/quizagain.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, setup_admin  # noqa: E402

from nexus.stats import quizagain as qa  # noqa: E402

DAY = 86400.0
T0 = 1_790_000_000.0


def _q(i):
    return {"id": f"q{i}", "kind": "clutch", "kind_label": "Alone at the end", "map": "Haven", "round": i, "side": "attack", "match_id": "m",
            "question": f"Question {i}?", "options": ["a", "b", "c", "d"], "best": 1, "why": "w", "happened": "h", "won": False}


def test_a_wrong_answer_comes_back_until_it_is_learned():
    d = {"created": T0, "questions": [_q(1), _q(2), {**_q(3), "rating": "unrealistic"}]}
    assert qa.note(d, [True, False, False], T0) == 1 and qa.note(d, [True, False, False], T0) == 0
    assert qa.due(d, T0 + DAY) == []
    x = qa.due(d, T0 + 2 * DAY)[0]
    assert x["options"][x["best"]] == "b" and sorted(x["options"]) == ["a", "b", "c", "d"] and qa.find(d, x["id"])["id"] == "q2"
    d["questions"] = []                                                    # a new quiz: the deck stays
    t = T0 + 2 * DAY
    assert qa.answer(d, x["id"], "b", t) == {"ok": True, "learned": False, "due": d["again"][0]["due"]}
    assert not qa.due(d, t + 4 * DAY) and qa.due(d, t + 5 * DAY)
    assert qa.answer(d, x["id"], "a", t + 5 * DAY)["ok"] is False and d["again"][0]["step"] == 0 and d["again"][0]["misses"] == 2
    for _ in range(3):
        r = qa.answer(d, x["id"], "b", t)
    assert r["learned"] and d["again"] == [] and d["learned"] == 1 and qa.next_day(d) == "" and qa.answer(d, "x", "b") is None


def test_the_order_of_the_answers_changes():
    d = {"created": T0, "questions": [_q(i) for i in range(1, 9)]}
    qa.note(d, [False] * 8, T0)
    assert len({tuple(x["options"]) for x in qa.due(d, T0 + 2 * DAY)}) > 1


def test_page_home_and_api(app):
    c = setup_admin(app)
    pid = add_profile(c)
    sr = app.extensions["nexus"]["stats"]
    h = {"Origin": "http://localhost"}
    sr.save_quiz(pid, {"created": T0, "questions": [_q(1), _q(2)]})
    assert c.post(f"/api/profiles/{pid}/quiz/result", json={"answers": [1, 0]}, headers=h).get_json()["back"] == 1
    assert "1 question will come back" in c.get(f"/profiles/{pid}/quiz").get_data(as_text=True)
    d = sr.read_quiz(pid)
    d["again"][0]["due"] = "2026-01-01"
    sr.save_quiz(pid, d)
    home = c.get("/").get_data(as_text=True)
    assert "1 quiz question back" in home and "0-day streak" in home
    page = c.get(f"/profiles/{pid}/quiz?again=1").get_data(as_text=True)
    assert "Question 2?" in page and "Question 1?" not in page and "quiz/again" in page
    uid = d["again"][0]["uid"]
    r = c.post(f"/api/profiles/{pid}/quiz/again", json={"answers": [{"id": uid, "text": "b"}, {"id": "x", "text": "b"}]}, headers=h)
    assert r.get_json() == {"ok": True, "right": 1, "learned": 0, "of": 1}
    assert c.post(f"/api/profiles/{pid}/quiz/again", json=[], headers=h).status_code == 400
