"""4.99.1: the role quiz takes about 5 minutes; the follow-ups depend on the answers and are random per run."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import rolequiz as rq  # noqa: E402


def play(role, seed):
    ans = {}
    while (q := rq.next_question(ans, seed)) is not None:
        ans[q["id"]] = max(range(len(q["a"])), key=lambda i: (q["a"][i][1].get(role, 0), -i))
    return ans


def test_bank_and_runs():
    assert len(rq.BANK) >= 35 and len(rq.BY_ID) >= len(rq.BANK) and rq.TOTAL == 20
    for q in rq.BANK:
        assert 4 <= len(q["a"]) <= 5 and all(set(w) <= set(rq.ROLES) for _a, w in q["a"])
    for role in rq.ROLES:                                   # someone who always answers like a role gets that role
        a = play(role, "s")
        le = rq.lean(a)
        assert len(a) == rq.TOTAL and max(le, key=le.get) == role, (role, le)
    assert all(qid in rq.CORE for qid in list(play("Entry", "s"))[:rq.CORE_N])
    e, p = play("Entry", "x"), play("Support", "x")
    assert len(set(e) & set(p)) < rq.TOTAL - 5                     # different answers, different follow-ups
    assert list(play("Entry", "x")) == list(e)                    # the same run is the same
    q = rq.BY_ID["start"]
    assert sorted(i for i, _t in rq.options(q, "x")) == list(range(len(q["a"])))
    assert rq.sureness({"Entry": 80, "IGL": 50}) == "clear" and rq.sureness({"Entry": 60, "IGL": 55}) == "close"
    assert rq.lean({"start": 0})["Entry"] == 100 and rq.lean({"nope": 1, "start": 9}) == {r: 0 for r in rq.ROLES}


def test_quiz_flow(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    pid = add_profile(c)
    url = f"/profiles/{pid}/role-quiz"
    _st = app.extensions["nexus"]["store"]                                              # 5.3.2: only the player himself
    _st.update_user(_st.user_by_name("manuel").id, display_name="adv1ce#LFT")
    c.post(url, data={"act": "start"})
    page = c.get(url).data.decode()
    assert "Question 1 of 20" in page and "Previous question" not in page
    first = re.search(r'name="q" value="([^"]+)"', page).group(1)
    c.post(url, data={"act": "answer", "q": "wrong", "a": "0"})                     # not the current question: ignored
    assert "Question 1 of 20" in c.get(url).data.decode()
    c.post(url, data={"act": "answer", "q": first, "a": "1"})
    page = c.get(url).data.decode()
    assert "Question 2 of 20" in page and "Previous question" in page
    c.post(url, data={"act": "back"})
    assert "Question 1 of 20" in c.get(url).data.decode()
    c.post(url, data={"act": "stop"})
    assert "Start the quiz" in c.get(url).data.decode()
    store = app.extensions["nexus"]["store"]
    assert store is not None and json.dumps(rq.BANK)
