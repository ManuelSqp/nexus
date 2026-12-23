"""5.160.0: a web page as text: headings, tables, links, the part or the word asked for, and pages that are broken on purpose."""
from nexus.coach import webpage as wp
from nexus.coach import websearch as ws

WIKI = "https://wiki.playvalorant.com/en-us/Astra"
FILL = "".join(f"<p>Line {i} about the lore of Astra and her stars.</p>" for i in range(400))
HISTORY = """<h2>Update History</h2><h3>v13.05</h3><ul><li>Bug fix: smokes no longer block flashes while they fade</li></ul>
<h3>v11.08</h3><ul><li><a href="/en-us/Gravity_Well">Gravity Well</a>: Nerf, cooldown 45s to 60s</li></ul>"""
PAGE = f"""<html><head><title>Astra - Wiki</title><style>p{{}}</style></head><body><nav><a href="/x">Menu</a></nav><main><h1>Astra</h1>{FILL}
<table><tr><th>Ability</th><th>Cooldown</th></tr><tr><td>Nova Pulse</td><td>60</td></tr></table>{HISTORY}<script>alert(1)</script></main><footer>About</footer></body></html>"""


def test_a_page_as_text():
    p = wp.parse(PAGE, WIKI)
    assert p["title"] == "Astra - Wiki" and p["text"].startswith("# Astra\nLine 0 about") and "Nova Pulse | 60" in p["text"]
    assert "## Update History\n### v13.05\n- Bug fix" in p["text"] and ("Gravity Well", "https://wiki.playvalorant.com/en-us/Gravity_Well") in p["links"]
    assert not any(x in p["text"] for x in ("alert", "Menu", "About"))
    assert "real text" in wp.parse("<nav>menu " + "<p>real text</p>" * 30, WIKI)["text"]              # a menu that never ends
    assert wp.parse("<p>a</p><p> | | </p><p>b</p>", WIKI)["text"] == "a\nb"


def test_a_broken_page_doesnt_keep_it_busy():
    import time
    t = time.time()
    for x in ("<nav>", "<a href=x>", "<script ", "<td>", "<", "<h2>"):
        wp.parse(x * (400_000 // len(x)), WIKI)
        ws.html_text(x * (400_000 // len(x)))
    assert time.time() - t < 20
    assert ws.html_text("<nav>a<b>x</b></nav >one<SCRIPT>s</script><style>t</STYLE> two<nav>three") == "one two three"


def test_find_and_parts():
    t = wp.parse(PAGE, WIKI)["text"]
    f = wp.found(t, "update history", 3000)
    assert f.startswith("(from character ") and "\n## Update History" in f and "45s to 60s" in f and len(f) < 3100
    assert "v13.05" in wp.found(t, "flashes fade smokes", 2000)                                    # not together: the line that has them all
    assert wp.found(t, "Breeze", 2000) == ""
    many = wp.found(t, "lore", 2000)
    assert len(many) < 2200 and "more places on this page" in many
    a = wp.part(t, 0, 2000)
    end = int(a.rsplit("start=", 1)[1].rstrip(")"))
    assert t[:end] + "\n(characters" in a and wp.part(t, end, 2000).startswith(t[end:end + 50]) and "go on" not in wp.part(t, len(t) - 100, 2000)
    assert wp.part("short", 0, 2000) == "short" and wp.part(t, 10 ** 9, 500)
    assert "Update History (" in wp.headings(t)
