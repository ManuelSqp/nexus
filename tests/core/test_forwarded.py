"""5.130.3: behind the reverse proxy (plain http to Nexus, X-Forwarded-Proto: https) every address Nexus shows or
links to is the https one the browser uses: the address for the Windows app, the healthz URL, link previews.
Only a proxy on this machine or the LAN is believed; straight from the internet the headers are ignored.
5.131.2: the addresses are parsed and their scheme and host compared exactly (CodeQL: a substring check on a URL)."""
import re
from urllib.parse import urlsplit

from helpers import setup_admin

HOST = "nexus.example.ch"
PROXY = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": HOST}


def _urls(page: str) -> list[tuple[str, str, str]]:
    """Every absolute http(s) address in the page as (scheme, host, path)."""
    out = []
    for u in re.findall(r"https?://[^\s\"'<>]+", page):
        p = urlsplit(u)
        out.append((p.scheme, p.hostname or "", p.path))
    return out


def _schemes(page: str, host: str) -> set[str]:
    return {s for s, h, _ in _urls(page) if h == host}


def test_addresses_are_https_behind_the_proxy(app):
    c = setup_admin(app)
    assert _schemes(c.get("/this-pc", headers=PROXY).get_data(as_text=True), HOST) == {"https"}
    health = _urls(c.get("/admin/health", headers=PROXY).get_data(as_text=True))
    assert ("https", HOST, "/healthz") in health
    home = c.get("/", headers=PROXY).get_data(as_text=True)
    assert _schemes(home, HOST) == {"https"}                                               # og:url/og:image


def test_forms_still_work_through_the_proxy(app):
    c = setup_admin(app)
    r = c.post("/account", headers={**PROXY, "Origin": f"https://{HOST}"}, data={})
    assert r.status_code != 403


def test_headers_from_the_internet_are_ignored(app):
    c = setup_admin(app)
    page = c.get("/this-pc", headers=PROXY, environ_base={"REMOTE_ADDR": "8.8.8.8"}).get_data(as_text=True)
    assert _schemes(page, HOST) == set()


def test_no_proxy_headers_nothing_changes(app):
    c = setup_admin(app)
    assert "http" in _schemes(c.get("/this-pc").get_data(as_text=True), "localhost")
