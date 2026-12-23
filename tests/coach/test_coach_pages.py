"""5.160.0: the coach picks the web pages it opens, reads them in parts, finds words on them and opens the player's links."""
import pytest

from nexus.assist import askcoach as ac
from nexus.assist import coachtools as ct
from nexus.coach import tooluse as tu
from nexus.coach import webpage as wp
from nexus.coach import websearch as ws

WIKI = "https://wiki.playvalorant.com/en-us/Astra"
FILL = "".join(f"<p>Line {i} about the lore of Astra and her stars.</p>" for i in range(400))
HISTORY = """<h2>Update History</h2><h3>v13.05</h3><ul><li>Bug fix: smokes no longer block flashes while they fade</li></ul>
<h3>v11.08</h3><ul><li><a href="/en-us/Gravity_Well">Gravity Well</a>: Nerf, cooldown 45s to 60s</li></ul>"""
PAGE = f"""<html><head><title>Astra - Wiki</title><style>p{{}}</style></head><body><nav><a href="/x">Menu</a></nav><main><h1>Astra</h1>{FILL}
<table><tr><th>Ability</th><th>Cooldown</th></tr><tr><td>Nova Pulse</td><td>60</td></tr></table>{HISTORY}<script>alert(1)</script></main><footer>About</footer></body></html>"""


@pytest.fixture
def web(monkeypatch):
    """A small internet: address -> HTML, or a reason why it can't be read."""
    pages, asked = {WIKI: PAGE}, []

    def download(url, max_bytes=0, seconds=0):
        asked.append(url)
        p = pages.get(url, "the site answered with an error (404)")
        return (url, "text/html; charset=utf-8", p.encode()) if p.startswith("<") else p
    monkeypatch.setattr(ws, "download", download)
    wp._pages.clear()
    yield pages, asked
    wp._pages.clear()


def look(tmp_path, hits=()):
    return ct.Look([], tmp_path, "", None, search=lambda q, n=6: [dict(h) for h in hits][:n])


def test_a_search_lists_eight_and_riot_first(tmp_path, web):
    hits = [{"title": f"Guide {i}", "url": f"https://guide{i}.com/a", "snippet": "Astra " * 100} for i in range(9)]
    hits.insert(6, {"title": "Astra", "url": WIKI, "snippet": "x"})
    k = look(tmp_path, hits)
    r = k.search_web({"query": "astra changes"})
    assert r.startswith(f"[1] Astra ({WIKI})") and "[8]" in r and "[9]" not in r and web[1] == [] and len(r) < 3500
    assert not wp.trusted("https://notplayvalorant.com/") and not wp.trusted("https://playvalorant.com.evil.org/") and wp.trusted("https://playvalorant.com/x")


def test_which_pages_it_may_open(tmp_path, web):
    pages, asked = web
    pages.update({"https://a.org/1": "<h1>One</h1>" + FILL + '<a href="/2">the second part</a>', "https://a.org/2": "<h1>Two</h1>" + FILL, "https://mine.ch/n?x=1": "<p>mine</p>" + FILL})
    k = look(tmp_path, [{"title": "One", "url": "https://a.org/1", "snippet": ""}])
    for bad in ("https://a.org/1", "https://evil.org/?q=my+stats", "7", "http://10.0.0.1/", "file:///etc/passwd", "http://playvalorant.com@evil.org/"):
        with pytest.raises(tu.ToolError, match="can be opened"):
            k.open_page({"page": bad})
    assert asked == []
    k.search_web({"query": "x"})
    assert k.open_page({"page": "[1]"}).startswith("[1] a.org (https://a.org/1)\n# One")
    assert k.open_page({"page": "https://a.org/2"}).startswith("[2] ")                                 # linked on a page it opened
    k.allow("What does https://mine.ch/n?x=1, say?")
    assert "mine" in k.open_page({"page": "mine.ch/n?x=1"}) and "Astra" in k.open_page({"page": WIKI})      # the player's link, Riot's wiki
    assert k.page_name({"page": "1", "find": "Update, History"}) == "a.org, Update  History" and k.page_name({"page": "77"}) == ""


def test_five_pages_and_broken_ones_dont_count(tmp_path, web):
    pages, asked = web
    hits = [{"title": f"P{i}", "url": f"https://p{i}.org/", "snippet": ""} for i in range(8)]
    pages.update({f"https://p{i}.org/": "<p>text</p>" + FILL for i in range(8) if i != 1})
    pages["https://p2.org/"] = "<div id=app></div>"
    k = look(tmp_path, hits)
    k.search_web({"query": "x"})
    with pytest.raises(tu.ToolError, match=r"404.*doesn't count"):
        k.open_page({"page": "2"})
    with pytest.raises(tu.ToolError, match="without a browser"):
        k.open_page({"page": "3"})
    for n in "14567":
        k.open_page({"page": n})
    with pytest.raises(tu.ToolError, match="opened 5 pages"):
        k.open_page({"page": "8"})
    assert "lore" in k.open_page({"page": "1", "find": "lore"}) and len(asked) == 7                         # an open one again: fine, and not loaded twice


class Model:
    model, context_tokens = "m", 16384

    def __init__(self, *turns):
        self.turns = list(turns)

    def tool_turn(self, system, messages, tools, allow=True, typing=None):
        self.system, self.seen, self.tools = system, [dict(m) for m in messages], [t.name for t in tools]
        t = self.turns.pop(0)
        return {"text": t, "calls": []} if isinstance(t, str) else {"text": "", "calls": [{"id": "1", "name": t[0], "args": t[1]}]}


def test_when_was_astra_changed(tmp_path, web):
    m = Model(("open_page", {"page": WIKI, "find": "Update History"}), "Her numbers last changed in 11.08 [1].")
    steps = []
    out = ac.answer(m, "Me", "English", "When was Astra last changed?", [], {}, look=look(tmp_path), step=steps.append)
    assert "45s to 60s" in m.seen[-1]["content"] and "Gravity_Well" in m.seen[-1]["content"] and "Update\n  History" in m.system
    assert out["sources"] == [{"title": "Astra - Wiki", "url": WIKI}] and out["looked"] == [{"name": "open_page", "label": "Page", "detail": "wiki.playvalorant.com, Update History"}]
    assert "Opening a page|wiki.playvalorant.com, Update History" in steps
    k = ct.Look([], tmp_path, "", None)                                                                # web search off: no pages, no rules about them
    m = Model("ok")
    ac.answer(m, "Me", "English", "https://a.org/1", [], {}, look=k)
    assert "open_page" not in m.tools and "search_web" not in m.system


def test_five_long_pages_fit_a_small_model(tmp_path, web):
    pages, _ = web
    pages.update({f"https://p{i}.org/": f"<h1>Page {i}</h1>" + FILL * 4 for i in range(5)})
    m = Model(("search_web", {"query": "x"}), *[("open_page", {"page": str(i + 1)}) for i in range(5)], "done")
    out = ac.answer(m, "Me", "English", "q", [], {"profile": "x" * 6000}, look=look(tmp_path, [{"title": f"P{i}", "url": f"https://p{i}.org/", "snippet": ""} for i in range(5)]))
    res = [x["content"] for x in m.seen if x["role"] == "tool"]
    assert len(out["looked"]) == 6 and all(f"# Page {i}" in res[i + 1] and len(res[i + 1]) > 1000 for i in range(5))
    assert len(m.system) + sum(len(x["content"]) for x in m.seen) < 16384 * tu.CHARS_PER_TOKEN
