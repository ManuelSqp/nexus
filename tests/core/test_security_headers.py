"""5.39: security headers on every answer (a content policy on pages: own scripts and styles, pictures and media from
anywhere, no plugins, no framing by other sites); NEXUS_CSP=off turns the policy off; dependency minimums past the
known fixed issues."""
from pathlib import Path

from helpers import setup_admin

ROOT = Path(__file__).parents[2]


def test_headers(app, monkeypatch):
    c = setup_admin(app)
    r = c.get("/account")
    h = r.headers
    assert h["X-Content-Type-Options"] == "nosniff" and h["X-Frame-Options"] == "SAMEORIGIN"
    assert "microphone=()" in h["Permissions-Policy"] and h["Cross-Origin-Opener-Policy"] == "same-origin"
    csp = h["Content-Security-Policy"]
    for x in ("default-src 'self'", "script-src 'self' 'unsafe-inline'", "img-src 'self' data: blob: https:",
              "object-src 'none'", "frame-ancestors 'self'", "base-uri 'self'", "worker-src 'self' blob:"):
        assert x in csp, x
    j = c.get("/i18n/de.json")
    assert j.headers["X-Content-Type-Options"] == "nosniff" and "Content-Security-Policy" not in j.headers
    monkeypatch.setenv("NEXUS_CSP", "off")
    assert "Content-Security-Policy" not in c.get("/account").headers and c.get("/account").headers["X-Frame-Options"]


def test_dependency_minimums_and_version():
    import nexus
    py = (ROOT / "pyproject.toml").read_text()
    for x in ('"requests>=2.32.4"', '"jinja2>=3.1.6"', '"flask>=3.1.1"', '"werkzeug>=3.1.4"', '"urllib3>=2.5"'):
        assert x in py, x
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 39, 0)
    assert "## 5.39.0" in (ROOT / "CHANGELOG.md").read_text()
