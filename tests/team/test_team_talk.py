"""5.149.0: open strat questions (stats/stratopen.py) and short polls (stats/polls.py), web/teamtalk.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import setup_admin  # noqa: E402

from nexus import demo  # noqa: E402
from nexus.i18n import tr  # noqa: E402
from nexus.stats import polls as pl  # noqa: E402
from nexus.stats import stratopen as so  # noqa: E402

H = {"Origin": "http://localhost"}
AG = lambda *a: [{"t": "agent", "a": x, "id": x, "x": 1, "y": 1} for x in a]  # noqa: E731


def _s(i, name, side, **data):
    return {"id": i, "name": name, "side": side, "map": "Haven", "data": data}


def test_what_the_strat_book_does_not_say():
    good = _s(1, "A execute", "attack", steps=[{"call": "Go A", "items": AG("Jett", "Omen")}, {"items": []}], jobs={"Jett": "dash", "Omen": "smoke"})
    bad = _s(2, "Default", "attack", steps=[{"items": AG("Jett", "Omen", "Sova")}], jobs={"Jett": "dash"})
    empty = _s(3, "Setup B", "defense", steps=[{"items": []}])
    auto = _s(4, "vs them", "attack", prep={"auto": 1}, steps=[{"items": AG("Jett")}])
    f = so.found([good, bad, empty, auto], "Haven", ["Jett", "Omen", "Fade", "Killjoy", "Raze"])
    assert [x["key"] for x in f] == ["2:call", "2:jobs", "2:steps", "2:comp", "3:empty", "Haven:retake"]
    assert f[1]["parts"] == [("text", "No job yet for"), ("name", "Omen and Sova")] and f[3]["parts"][1] == ("name", "Sova")
    for x in f + so.found([], "Haven"):
        assert all(tr(s, "de") != s for k, s in x["parts"] if k == "text"), x
    v = so.view([good], "Haven", {"skip": ["Haven:retake"], "asked": [{"id": "a", "map": "Haven", "text": "?", "answer": "x", "answered_at": 1}, {"id": "b", "map": "Haven", "text": "?"},
                                                                      {"id": "c", "map": "Bind", "text": "?"}]})
    assert v["skipped"] == 1 and [x["id"] for x in v["asked"]] == ["b", "a"] and v["answered"] == 1 and v["open"] == 1 + len(v["found"])


def test_a_poll():
    assert pl.make(1, "me", "Q?", ["a"]) is None and pl.make(1, "me", "", ["a", "b"]) is None
    p = pl.make(1, "me", " Which  map? ", ["Haven", "Haven", "Bind", ""], days=2, now=1.0)
    assert p["q"] == "Which map?" and p["options"] == ["Haven", "Bind"] and p["until"] == 1 + 2 * 86400
    assert pl.vote(p, 1, 0, 3, now=1.0) and pl.vote(p, 1, 1, 3, now=1.0) and p["votes"] == {"1": 1}          # changed
    assert pl.vote(p, 1, 1, 3, now=1.0) and p["votes"] == {} and not pl.vote(p, 1, 5, 3, now=1.0)             # taken back
    for u in (1, 2, 3):
        pl.vote(p, u, 0 if u < 3 else 1, 3, now=1.0)
    v = pl.view(p, 1, {1: "A", 2: "B", 3: "C"}, now=2.0)
    assert not v["open"] and v["won"] == ["Haven"] and v["rows"][0]["who"] == ["A", "B"] and not pl.vote(p, 1, 1, 3, now=2.0)
    assert pl.view({**p, "secret": True}, 1, {}, now=2.0)["rows"][0]["who"] == []


def test_pages(app):
    c = setup_admin(app)
    ext = app.extensions["nexus"]
    store = ext["store"]
    uid = store.user_by_name("manuel").id
    tid = demo.create(store, ext["stats"], uid, seed=1)
    url = f"/teams/{tid}/questions"
    page = c.get(url + "?map=Ascent").get_data(as_text=True)
    assert "A split" in page and "No retake yet" in page
    c.post(url, data={"act": "ask", "map": "Ascent", "text": "Who <smokes>?"}, headers=H)
    page = c.get(url + "?map=Ascent").get_data(as_text=True)
    qid = ext["strat_questions_view"](store.team(tid), "Ascent")["asked"][0]["id"]
    assert "Who &lt;smokes&gt;?" in page
    n = ext["strat_questions"](store.team(tid), "Ascent")
    c.post(url, data={"act": "answer", "map": "Ascent", "id": qid, "text": "Clove"}, headers=H)
    c.post(url, data={"act": "skip", "map": "Ascent", "key": "Ascent:retake"}, headers=H)
    assert ext["strat_questions"](store.team(tid), "Ascent") == n - 2
    c.post(url, data={"act": "unskip", "map": "Ascent"}, headers=H)
    assert ext["strat_questions"](store.team(tid), "Ascent") == n - 1
    assert c.post(url, data={"act": "ask", "map": "Nowhere", "text": "x"}, headers=H).status_code == 400

    url = f"/teams/{tid}/polls"
    c.post(url, data={"act": "new", "q": "Thursday?", "o": ["Yes", "No"], "days": "3"}, headers=H)
    assert "Thursday?" in c.get("/").get_data(as_text=True)
    p = ext["open_polls"](store.team(tid), uid)[0]
    assert c.post(url, data={"act": "vote", "id": p["id"], "i": "0", "next": "home"}, headers=H).headers["Location"] == "/"
    assert ext["open_polls"](store.team(tid), uid) == [] and "Thursday?" not in c.get("/").get_data(as_text=True)
    assert "Result:" in c.get(url).get_data(as_text=True)                              # the only voter: closed
    assert c.post(url, data={"act": "vote", "id": "nope", "i": "0"}, headers=H).status_code == 404
