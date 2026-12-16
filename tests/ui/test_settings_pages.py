"""5.123: Settings in five pages; saving one page leaves the others' settings alone."""
from helpers import setup_admin


def _form(page, html):
    """The fields a browser would send for that page: every input's current value, checked boxes only."""
    import re
    form = html[html.index('<input type="hidden" name="_page"'):html.index("Save settings")]
    out = {}
    for tag in re.findall(r"<(?:input|select|textarea)\b[^>]*>", form):
        name = re.search(r'name="([^"]+)"', tag)
        if not name:
            continue
        typ = (re.search(r'type="([^"]+)"', tag) or [None, "text"])[1]
        if typ == "checkbox":
            if "checked" in tag:
                out[name[1]] = "1"
            continue
        val = re.search(r'value="([^"]*)"', tag)
        out[name[1]] = val[1] if val else ""
    for sel in re.finditer(r'<select[^>]*name="([^"]+)"[^>]*>(.*?)</select>', form, re.S):
        opt = re.search(r'<option[^>]*value="([^"]*)"[^>]*selected', sel[2]) or re.search(r'<option[^>]*value="([^"]*)"', sel[2])
        out[sel[1]] = opt[1] if opt else ""
    for ta in re.finditer(r'<textarea[^>]*name="([^"]+)"[^>]*>(.*?)</textarea>', form, re.S):
        import html as h
        out[ta[1]] = h.unescape(ta[2])
    return out


def _norm(d):
    """"2" and "2.0" are the same number (a page saves its own numbers back in its own format)."""
    def one(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return v
    return {k: one(v) for k, v in d.items()}


def test_pages_save_only_their_own(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    store.set("allow_signup", "1")
    store.set("status_public", "1")
    store.set("ollama_think", "on")
    store.set("workers", "2")
    before = {k: store.get(k) for k in ("allow_signup", "status_public", "ollama_think", "workers", "backup_on",
                                        "minimap_roi", "sample_fps", "claude_fallback", "comp_rules_yaml")}
    for page in ("data", "coach", "video", "server", "connections"):
        html = c.get(f"/settings?page={page}").data.decode()
        assert 'aria-current="page"' in html
        r = c.post("/settings", data=_form(page, html))
        assert r.headers["Location"].endswith(f"/settings?page={page}")
        flashed = c.get(f"/settings?page={page}").data.decode()
        errors = [e for e in flashed.split('<div class="flash error">')[1:] if not e.startswith("Ollama is not reachable")]
        assert "Settings saved." in flashed and not errors, (page, errors[:1])      # (no Ollama in the tests)
        assert _norm({k: store.get(k) for k in before}) == _norm(before), page      # nothing else changed
    c.post("/settings", data={**_form("server", c.get("/settings?page=server").data.decode()), "allow_signup": ""})
    assert store.get("allow_signup") == "0"                                         # the server page still turns it off


def test_sections_by_page_and_old_links(app):
    c = setup_admin(app)
    data = c.get("/settings").data.decode()
    assert 'id="henrik"' in data and 'id="comprules"' in data and 'id="backup"' not in data and 'id="ollama"' not in data
    server = c.get("/settings?page=server").data.decode()
    assert 'id="backup"' in server and 'id="server"' in server and 'id="henrik"' not in server
    assert 'id="mail"' in c.get("/settings?page=connections").data.decode()
    assert "'restore-part': 'server'" in data                                       # /settings#backup finds its page
