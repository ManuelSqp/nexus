"""5.130.3: behind the reverse proxy (plain http to Nexus, X-Forwarded-Proto: https) every address Nexus shows or
links to is the https one the browser uses: the address for the Windows app, the healthz URL, link previews.
Only a proxy on this machine or the LAN is believed; straight from the internet the headers are ignored."""
from helpers import setup_admin

PROXY = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "nexus.example.ch"}


def test_addresses_are_https_behind_the_proxy(app):
    c = setup_admin(app)
    page = c.get("/this-pc", headers=PROXY).get_data(as_text=True)
    assert "https://nexus.example.ch" in page and "http://nexus.example.ch" not in page
    health = c.get("/admin/health", headers=PROXY).get_data(as_text=True)
    assert "https://nexus.example.ch/healthz" in health
    home = c.get("/", headers=PROXY).get_data(as_text=True)
    assert 'content="https://nexus.example.ch/' in home and "http://nexus.example.ch" not in home   # og:url/og:image


def test_forms_still_work_through_the_proxy(app):
    c = setup_admin(app)
    r = c.post("/account", headers={**PROXY, "Origin": "https://nexus.example.ch"}, data={})
    assert r.status_code != 403


def test_headers_from_the_internet_are_ignored(app):
    c = setup_admin(app)
    page = c.get("/this-pc", headers=PROXY, environ_base={"REMOTE_ADDR": "8.8.8.8"}).get_data(as_text=True)
    assert "nexus.example.ch" not in page


def test_no_proxy_headers_nothing_changes(app):
    c = setup_admin(app)
    assert "http://localhost" in c.get("/this-pc").get_data(as_text=True)
