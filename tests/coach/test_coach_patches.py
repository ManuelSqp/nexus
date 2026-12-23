"""5.160.2: "When was Astra last changed" in one look-up, and an answer that never ends with what the coach is about to do."""
import pytest

from nexus.assist import askcoach as ac
from nexus.assist import coachtools as ct
from nexus.assist import patchtools as pt
from nexus.coach import tooluse as tu
from nexus.coach import webpage as wp
from nexus.coach import websearch as ws
from nexus.coach.llm import NoAnswer

FILL = "".join(f"<p>Line {i} about lore and v1.0{i % 9} trivia.</p>" for i in range(500))
AGENT = f"""<title>Astra - Wiki</title><main><h1>Astra</h1><ul><li>Update History</li></ul>{FILL}<h2>Update History</h2><h3>All Platforms</h3>
<p><a href="/en-us/Patch_Notes/13.09">v13.09</a></p><ul><li><b>Astral Form</b><ul><li><img alt="Added.png">Official passive name assigned</li></ul></li></ul>
<p>v13.05</p><ul><li>Nebula/Dissipate<ul><li><img alt="Bugfix"><img alt="Nerf">Would block flashes after dissipating</li></ul></li></ul>
<p>v11.08</p><ul><li>Gravity Well<ul><li><img alt="Nerf">Vulnerable 5s &gt; 2.5s</li></ul></li><li>Nova Pulse<ul><li><img alt="a big picture of Astra">Cooldown 45s &gt; 60s</li></ul></li></ul>
<p>v9.05</p><ul><li>Stars 4 &gt; 5</li></ul><h2>Gallery</h2><p>v7.01 picture</p></main>"""
LIST = """<title>Patch Notes</title><main><h1>Patch Notes</h1><table><tr><th>Act</th><th>Patch</th><th>Date Released</th></tr>
<tr><td>5</td><td><a href="x">v13.05</a></td><td>September 1st, 2026</td></tr><tr><td>6</td><td>v13.11</td><td>December 1st, 2026</td></tr>
<tr><td>1</td><td>v11.08</td><td>October 14th, 2025</td></tr><tr><td>1</td><td>v9.05</td><td>September 10th, 2024</td></tr></table></main>"""
PATCH = f"<title>Patch 13.11</title><main><h1>13.11</h1><h2>Weapons</h2><p>Warden: cheaper now</p>{FILL}</main>"


@pytest.fixture
def web(monkeypatch):
    pages = {pt.WIKI + "Astra": AGENT, pt.WIKI + "KAYO": AGENT.replace("Astra", "KAY/O"), pt.LIST: LIST, pt.LIST + "/13.11": PATCH}
    asked = []

    def download(url, max_bytes=0, seconds=0):
        asked.append(url)
        p = pages.get(url)
        return (url, "text/html; charset=utf-8", p.encode()) if p else "the site answered with an error (404)"
    monkeypatch.setattr(ws, "download", download)
    wp._pages.clear()
    yield pages, asked
    wp._pages.clear()


def look(tmp_path, hits=8):
    return ct.Look([], tmp_path, "", None, search=lambda q, n=6: [{"title": f"{q} {i}", "url": f"https://g{i}.org/{q[-1]}", "snippet": "x"} for i in range(hits)][:n])


def test_every_change_with_its_date(tmp_path, web):
    pages, asked = web
    k = look(tmp_path)
    r = pt.agent_changes(k, {"agent": "astra"})
    assert r.startswith("[1] Every change to Astra") and asked == [pt.WIKI + "Astra", pt.LIST]
    order = [r.index(x) for x in ("v13.09 (date unknown)", "v13.05 (September 1st, 2026)", "v11.08 (October 14th, 2025)", "v9.05 (September 10th, 2024)")]
    assert order == sorted(order) and "[Bugfix] [Nerf] Would block" in r and "5s > 2.5s" in r and "[Added] Official" in r
    assert "big picture" not in r and "Gallery" not in r and "v7.01" not in r and "trivia" not in r
    one = pt.agent_changes(k, {"agent": "Astra", "ability": "gravity well"})
    assert "v11.08" in one and "v13.05" not in one and len(asked) == 2                                # both pages are kept
    assert "newest changes" in pt.agent_changes(k, {"agent": "Astra", "ability": "Smokebomb"})
    assert "KAY/O" in pt.agent_changes(k, {"agent": "kayo"})
    with pytest.raises(tu.ToolError, match="isn't an agent.*Astra"):
        pt.agent_changes(k, {"agent": "Gandalf"})
    with pytest.raises(tu.ToolError, match="search_web"):
        pt.agent_changes(k, {"agent": "Jett"})
    small = pt.agent_changes(k, {"agent": "Astra"}, 520)
    assert "v13.09" in small and "Older changes: " in small and "9.05" in small.split("Older changes: ")[1]


def test_without_dates_or_with_another_layout(tmp_path, web):
    pages, _ = web
    del pages[pt.LIST]
    pages[pt.WIKI + "Omen"] = AGENT.replace("Astra", "Omen").replace("v13", "Patch no. 13").replace("v11", "no. 11").replace("v9", "no. 9").replace("v7", "no. 7").replace("v1.", "one ")
    assert "v11.08 (date unknown)" in pt.agent_changes(look(tmp_path), {"agent": "Astra"})
    assert "Vulnerable 5s > 2.5s" in pt.agent_changes(look(tmp_path), {"agent": "Omen"})


def test_a_patch(tmp_path, web):
    k = look(tmp_path)
    r = pt.patch_notes(k, {})
    assert r.startswith(f"[1] Patch 13.11 (December 1st, 2026), {pt.LIST}/13.11\n") and "Warden: cheaper now" in r and len(r) < 6200
    assert "isn't mentioned" in pt.patch_notes(k, {"patch": "v13.11", "about": "Astra"}) and "Warden" in pt.patch_notes(k, {"about": "warden"})
    with pytest.raises(tu.ToolError, match="newest patch is 13.11"):
        pt.patch_notes(k, {"patch": "13.2"})


class Model:
    model, context_tokens = "m", 16384

    def __init__(self, *turns):
        self.turns, self.asked = list(turns), []

    def tool_turn(self, system, messages, tools, allow=True, typing=None):
        self.system, self.names = system, [t.name for t in tools]
        self.asked.append((allow, messages[-1]["role"], messages[-1]["content"]))
        t = self.turns.pop(0)
        return {"text": t, "calls": []} if isinstance(t, str) else {"text": "", "calls": [{"id": "1", "name": t[0], "args": t[1]}] if allow else []}


PLANS = ["I'll open the patch notes index to see the full list of patches and check for Astra changes.", "Let me check the wiki.", "Okay, I need to look at Riot's page first.",
         "Ich schaue kurz in den Patchnotes nach.", "Ich werde die Seite öffnen und nachsehen."]


def test_what_is_only_announced():
    assert all(tu.announces(x) for x in PLANS)
    for x in ("Astra last changed in 11.08.", "I'll keep it short: look at your B Main deaths. You died there 9 times. Three were untraded. Hold deeper.",
              "I need to see M3 R7 again, but you pushed alone.", "Let me check: 11.08 was the last one [1].", "You need to look at the minimap more.", ""):
        assert not tu.announces(x), x


def test_the_whole_question(tmp_path, web):
    m = Model(("agent_changes", {"agent": "Astra"}), "Her numbers last changed in 11.08 [1].")
    out = ac.answer(m, "Me", "English", "When was Astra last changed", [], {}, look=look(tmp_path))
    assert out["looked"] == [{"name": "agent_changes", "label": "Patches", "detail": "Astra"}] and out["sources"][0]["url"] == pt.WIKI + "Astra"
    assert "agent_changes" in m.system and {"agent_changes", "patch_notes", "search_web", "open_page"} <= set(m.names)
    off = ct.Look([], tmp_path, "", None)
    m = Model("ok")
    ac.answer(m, "Me", "English", "q", [], {}, look=off)
    assert not {"agent_changes", "patch_notes"} & set(m.names)                                          # web search off: nothing from the web


def test_it_never_ends_with_a_plan(tmp_path, web):
    """What happened on 23 December: eleven look-ups, then "I'll open the patch notes index …" as the answer."""
    q = "When was Astra last changed"
    searches = [("search_web", {"query": f"astra {i}"}) for i in range(tu.MAX_CALLS)]
    m = Model(*searches, PLANS[0], "It was 11.08.")
    shown = []
    out = ac.answer(m, "Me", "English", q, [], {}, look=look(tmp_path), typing=shown.append)
    assert out["answer"] == "It was 11.08." and len(out["searched"]) == ct.SEARCHES
    assert "4 searches, the most" in m.asked[ct.SEARCHES + 1][2]
    allow, role, said = m.asked[-2]
    assert (allow, role) == (False, "user") and "can't look up anything more" in said and q in said      # it's told, with the question again
    m = Model("Let me check the wiki.", ("agent_changes", {"agent": "Astra"}), "11.08 [1].")            # announced, but not called: pushed once
    assert ac.answer(m, "Me", "English", q, [], {}, look=look(tmp_path))["answer"] == "11.08 [1]." and tu.DO_IT in m.asked[1][2]
    with pytest.raises(NoAnswer, match="didn't get to an answer"):
        ac.answer(Model(*[PLANS[0]] * 9), "Me", "English", q, [], {}, look=look(tmp_path))
