"""5.131.0: What's new shows 25 versions per page (the whole CHANGELOG was one page of 380 KB), with links to newer and
older ones; ?all=1 still shows everything at once, for searching. The parsed file is kept until it changes."""
import re

from helpers import setup_admin


def _blocks(page: str) -> list[str]:
    return re.findall(r'<div class="ver-block[^"]*">\s*<h3>([^<]+)', page)


def test_pages_of_25_and_all_at_once(app):
    from nexus import __version__
    from nexus.web import CHANGELOG_PER_PAGE, _changelog
    c = setup_admin(app)
    total = len([v for v in _changelog() if v["items"] or v["version"] != "Unreleased"])
    first = c.get("/changelog").get_data(as_text=True)
    shown = _blocks(first)
    assert len(shown) == CHANGELOG_PER_PAGE and shown[0] in (__version__, "Unreleased")
    assert "Older ›" in first and "‹ Newer" not in first and "Show all on one page" in first
    second = c.get("/changelog?page=1").get_data(as_text=True)
    assert "‹ Newer" in second and _blocks(second)[0] not in shown
    last = c.get("/changelog?page=999").get_data(as_text=True)                  # past the end: the last page
    assert "Older ›" not in last and _blocks(last)
    everything = c.get("/changelog?all=1").get_data(as_text=True)
    assert len(_blocks(everything)) == total and "Back to the newest" in everything
    assert len(first) * 4 < len(everything)


def test_parsed_once_until_the_file_changes(monkeypatch):
    from nexus import web
    calls = []
    real = web._parse_changelog
    monkeypatch.setattr(web, "_parse_changelog", lambda p: calls.append(p) or real(p))
    web._CHANGELOG_CACHE.clear()
    a = web._changelog()
    b = web._changelog()
    assert a is b and len(calls) == 1
