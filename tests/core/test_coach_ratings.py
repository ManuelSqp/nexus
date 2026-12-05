"""5.27: how good the coach is for you: a reason with a 👎 on a report's line (the coach is told it), the report's
model, engine and map kept with each vote, and Coach › Quality showing the ratings week by week and where the coach
is weak (by kind of line, reason, model and map)."""
import datetime
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import _run_with_model  # noqa: E402
from helpers import make_user, setup_admin  # noqa: E402

from nexus.coach.engine import WHY_PROMPT, load_votes  # noqa: E402
from nexus.web import coachratings as cr  # noqa: E402

ROOT = Path(__file__).parents[2]
FB = {"summary": "Fight at A", "importance": 2, "key_moment": {"time": "1:05", "what": "You peeked A Main alone"},
      "player": {"went_well": [], "mistakes": ["Peeked alone into two"], "better_option": "Wait for the flash"}}


def _t(d: datetime.date) -> float:
    return time.mktime(d.timetuple()) + 3600


def test_summary():
    today = datetime.date(2026, 12, 5)                         # a Saturday
    monday = today - datetime.timedelta(days=today.weekday())
    votes = ([{"vote": "up", "who": "you", "model": "gemma", "map": "Ascent", "t": _t(monday)}] * 6
             + [{"vote": "down", "who": "team", "model": "qwen", "map": "Bind", "why": "made_up", "t": _t(monday), "text": "x",
                 "job": "j1", "round": 4}] * 4
             + [{"vote": "down", "who": "team", "model": "qwen", "map": "Bind", "t": _t(monday - datetime.timedelta(weeks=2)),
                 "text": "old", "job": "j0", "round": 2}] * 2)
    s = cr.summary(votes, today)
    assert (s["up"], s["down"], s["n"], s["pct"]) == (6, 6, 12, 50)
    assert len(s["weeks"]) == cr.WEEKS and s["weeks"][-1] == {"start": monday.isoformat(), "up": 6, "down": 4, "pct": 60}
    assert s["weeks"][-3]["down"] == 2 and s["weeks"][-3]["pct"] == 0 and s["weeks"][0]["pct"] is None
    assert s["why"][0] == {"name": "It didn't happen", "up": 0, "down": 4, "n": 4, "pct": 0, "share": 67}
    assert s["why"][1]["name"] == "No reason given"
    assert {x["name"]: x["pct"] for x in s["model"]} == {"gemma": 100, "qwen": 0}
    assert {x["name"]: x["pct"] for x in s["who"]} == {"About you": 100, "About the team": 0}
    assert s["weak"][0]["pct"] == 0 and s["weak"][0]["n"] == 6 and s["weak"][0]["name"] in ("About the team", "qwen", "Bind")
    assert len(s["latest"]) == 6 and s["latest"][0]["why"] == "It didn't happen" and s["latest"][-1]["text"] == "old"
    empty = cr.summary([], today)
    assert empty["n"] == 0 and empty["pct"] is None and empty["weak"] == [] and set(cr.WHY) == set(WHY_PROMPT)


def test_why_with_a_vote_and_the_page(app, monkeypatch):
    c = setup_admin(app)
    job, _ = _run_with_model(app, c, monkeypatch, lambda n: FB)
    store = app.extensions["nexus"]["store"]
    meta = json.loads(Path(store.resolve(job.json_path)).read_text())["meta"]
    url = f"/api/jobs/{job.id}/vote"
    c.post(url, json={"round": 1, "who": "you", "text": "Peeked alone into two", "vote": "up", "why": "made_up"})
    c.post(url, json={"round": 2, "who": "team", "text": "Play safer", "vote": "down"})
    c.post(url, json={"round": 2, "who": "team", "text": "Play safer", "vote": "down", "why": "vague"})       # the reason
    c.post(url, json={"round": 3, "who": "key", "text": "Rotate earlier", "vote": "down", "why": "nonsense"})
    votes = json.loads((store.profile_dir(job.profile_id) / "feedback_votes.json").read_text())["votes"]
    by = {v["text"]: v for v in votes}
    assert "why" not in by["Peeked alone into two"] and by["Play safer"]["why"] == "vague" and "why" not in by["Rotate earlier"]
    assert by["Play safer"]["model"] == (meta.get("model") or "") and by["Play safer"]["map"] == meta["map"]
    assert by["Play safer"]["engine"] == (meta.get("engine") or "")
    liked, disliked = load_votes(store.profile_dir(job.profile_id) / "notes")
    assert "Play safer (why: too vague)" in disliked and "Rotate earlier" in disliked           # the coach is told why
    html = c.get(f"/jobs/{job.id}/report").data.decode()
    assert '"whys": {"2|Play safer": "vague"}' in html and '"why_list": [["made_up", "It didn' in html
    page = c.get("/quality").data.decode()
    assert 'id="ratings"' in page and "of the lines you rated helped" in page and "Too vague" in page
    assert f'href="/jobs/{job.id}"' in page
    # only your own players' votes
    c2 = make_user(app, c, "burn")
    assert "Rate the coach" in c2.get("/quality").data.decode()


def test_script_and_texts():
    js = (ROOT / "nexus/web/static/report_fb.js").read_text()
    for x in ("const showWhy = (on, sel) =>", "post(C.vote_url, {round, who, text, vote: 'down', why: w.dataset.why})",
              "showWhy(v === 'down', '');", "if (cur === 'down') showWhy(true, (C.whys || {})[key(round, text)] || '');"):
        assert x in js, x
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Your ratings of the coach", "It didn't happen", "Wrong round or player", "True, but not useful", "Too vague",
              "Bad advice", "No reason given", "Why lines didn't help", "By kind of line", "By model", "By map",
              "About you", "About the team", "Key moments", "Your latest 👎", "Weakest", "Thanks: the coach is told why"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 27, 0)
    assert "## 5.27.0" in (ROOT / "CHANGELOG.md").read_text()
