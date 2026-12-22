"""5.146.0: the coach asks about a round first, then answers what you say (assist/roundtalk.py)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import MATCH_ID, add_profile, setup_admin  # noqa: E402

from nexus import pipeline  # noqa: E402
from nexus.assist import roundtalk as rt  # noqa: E402
from nexus.i18n import tr  # noqa: E402

REPLY = {"plan": "Holding B was fine.", "facts": "It was 4v2 then.", "next_time": "Wait for Omen.", "verdict": "good plan, wrong moment"}


def _match(app):
    m = pipeline.load_match_from_file(app.extensions["nexus"]["store"].data_dir / "cache" / "matches" / f"{MATCH_ID}.json")
    return m, m.find_player("adv1ce", "LFT").puuid


def test_the_question_fits_what_happened(app, tmp_path):
    m, me = _match(app)
    qs = [rt.question(m, r, me, lambda x, y: "B Main") for r in m.rounds]
    for r, q in zip(m.rounds, qs):
        died = any(k.victim == me for k in r.kills)
        assert (q["key"] in ("won", "survived")) == (not died) and q["text"].endswith("?")
        assert not died or "at B Main" in q["text"]
        assert tr(q["text"], "de") != q["text"], q["text"]                          # every question has its German
    f = rt.facts(m, m.rounds[2], me)
    assert f["round"] == 3 and f["kills"] and any("you" in k for k in f["kills"]) and "your_death" in f
    t = rt.Talks(tmp_path / "t.json")
    a = t.ask_about(m, me, now=1000.0)
    assert a and a["round"] in {r.number for r in m.rounds if r.winning_team != m.players[me].team}
    assert t.ask_about(m, me) is None and t.open_ask(1000.0 + 86400) and t.open_ask(1000.0 + 4 * 86400) is None
    t.put({"match_id": MATCH_ID, "round": a["round"], "said": "x"})
    assert t.open_ask(1001.0) is None and t.get(MATCH_ID, a["round"])["said"] == "x"


def test_the_answer_comes_after_yours_and_is_kept_as_a_note(app, monkeypatch):
    c = setup_admin(app)
    pid = add_profile(c)
    ext = app.extensions["nexus"]
    sr, seen = ext["stats"], {}

    class LLM:
        model = "test"

        def chat_json(self, system, user, schema):
            seen.update(system=system, user=user)
            return dict(REPLY)
    monkeypatch.setattr(sr, "_llm", lambda p, choice=None: (LLM(), ext["store"].build_config(p)))
    url = f"/profiles/{pid}/round/{MATCH_ID}/3"
    page = c.get(url).get_data(as_text=True)
    assert "The coach asks" in page and "Tell the coach" in page
    h = {"Origin": "http://localhost"}
    assert c.post(url, data={"said": "  "}, headers=h).status_code == 302 and not sr.talks(pid).load()["talks"]
    c.post(url, data={"said": "I heard steps on B and wanted the info"}, headers=h)
    for _ in range(100):
        if (sr.status(f"talk:{pid}:{MATCH_ID}:3") or {}).get("status") in ("done", "error"):
            break
        time.sleep(0.05)
    assert sr.status(f"talk:{pid}:{MATCH_ID}:3")["status"] == "done", sr.status(f"talk:{pid}:{MATCH_ID}:3")
    assert "I heard steps on B" in seen["user"] and "never contradict" in seen["system"]
    page = c.get(url).get_data(as_text=True)
    assert "Holding B was fine." in page and "Wait for Omen." in page and "good plan, wrong moment" in page
    cfg = ext["store"].build_config(ext["store"].profile(pid))
    assert pipeline.read_notes(cfg, MATCH_ID)[3] == "I heard steps on B and wanted the info"
