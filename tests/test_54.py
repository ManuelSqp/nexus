"""5.4: the role quiz's situations; why each pick in the comps at a glance."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from nexus.stats import rolequiz as rq  # noqa: E402


def play(role, seed):
    ans = {}
    while (q := rq.next_question(ans, seed)) is not None:
        ans[q["id"]] = max(range(len(q["a"])), key=lambda i: (q["a"][i][1].get(role, 0), -i))
    return ans


def test_situations():
    assert len(rq.BANK) >= 35 and all(q["id"].startswith("x_") for q in rq.BANK)
    assert set(rq.CORE) <= {q["id"] for q in rq.BANK}
    for role in rq.ROLES:
        for seed in "abc":
            le = rq.lean(play(role, seed))
            assert max(le, key=le.get) == role
    assert rq.lean({"start": 0})["Entry"] == 100                     # a 4.99 answer still scores
    e, p = play("Entry", "x"), play("Support", "x")
    assert len(set(e) & set(p)) < rq.TOTAL - 4


def test_glance_why():
    tpl = (Path(__file__).resolve().parents[1] / "nexus" / "web" / "templates" / "team.html").read_text()
    assert "'main role' if 'main role' in w" in tpl and 'class="why"' in tpl
