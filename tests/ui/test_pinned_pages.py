"""5.153.0: pages pinned to the top of the menu."""
import ast
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, setup_admin  # noqa: E402

from nexus.web.ui import PINS_MAX, ui_prefs  # noqa: E402

H = {"Origin": "http://localhost"}


def test_pin_and_take_off(app):
    c = setup_admin(app)
    pid = add_profile(c)
    store = app.extensions["nexus"]["store"]
    pins = lambda: store.user_by_name("manuel").ui["pins"]     # noqa: E731
    page = c.get(f"/profiles/{pid}/deaths").get_data(as_text=True)
    assert "Pin this page" in page and 'class="pins"' not in page
    for ep in ("deaths_page", "ask_coach", "team_strats"):
        assert c.post("/account/pins", data={"page": ep}, headers=H).status_code == 302
    page = c.get(f"/profiles/{pid}/deaths").get_data(as_text=True)
    menu = page.split('class="pins"')[1].split("</div>")[0]
    assert f"/profiles/{pid}/deaths" in menu and "Ask the coach" in menu and "Strat book" not in menu       # no team yet: not shown
    assert "Take this page off" in page
    c.post("/account", data={"what": "style", "style": "classic"}, headers=H)                    # another setting keeps them
    c.post("/account/pins", data={"page": "deaths_page"}, headers=H)
    assert pins() == ["ask_coach", "team_strats"]
    for bad in ("nope", "job_report", "logout", "static"):
        assert c.post("/account/pins", data={"page": bad}, headers=H).status_code == 400, bad


def test_only_clean_names_and_at_most_eight():
    assert ui_prefs({"pins": ["a", "a", "b/c", 3, "<x>"]})["pins"] == ["a"] and ui_prefs({"pins": "x"})["pins"] == []
    assert len(ui_prefs({"pins": [f"p{i}" for i in range(20)]})["pins"]) == PINS_MAX


def _next(page: str) -> str:
    return html.unescape(re.search(r'name="next" value="([^"]*)"', page).group(1))


def test_pinning_stays_on_the_page(app):
    """5.153.1: it went to the pin address itself, which can't be opened."""
    c = setup_admin(app)
    pid = add_profile(c)
    for url in (f"/profiles/{pid}/deaths", f"/profiles/{pid}/deaths?map=Ascent&side=a%26b"):
        back = _next(c.get(url).get_data(as_text=True))
        assert back == url
        r = c.post("/account/pins", data={"page": "deaths_page", "next": back}, headers=H, follow_redirects=True)
        assert r.status_code == 200 and r.request.full_path.rstrip("?") == url
    for bad in ("https://example.com/", "//example.com", ""):                     # never to another site
        assert c.post("/account/pins", data={"page": "deaths_page", "next": bad}, headers=H).location == "/"


def test_a_buttons_address_opened_as_a_page(app):
    c = setup_admin(app)
    r = c.get("/account/pins")
    assert r.status_code == 405 and "Back to Home" in r.get_data(as_text=True) and "POST" in r.headers["Allow"]
    assert c.get("/api/uploads").is_json


def test_login_ran_out_while_pressing_a_button(app):
    setup_admin(app)
    out = app.test_client()
    assert "next" not in out.post("/account/pins", data={"page": "deaths_page"}, headers=H).location
    assert out.post("/account", headers=H).location.endswith("next=/account")     # also a page: back to it


def test_same_page_only_where_the_address_opens():
    """same_page() goes to the route's own address, so the route must also answer GET."""
    wrong = []
    for f in (Path(__file__).parents[2] / "nexus" / "web").glob("*.py"):
        for fn in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(fn, ast.FunctionDef) and any(isinstance(x, ast.Call) and getattr(x.func, "id", "") == "same_page" for x in ast.walk(fn)):
                decs = [ast.unparse(d) for d in fn.decorator_list]
                if any(".post(" in d or (".route(" in d and "POST" in d and "GET" not in d) for d in decs):
                    wrong.append(f"{f.name}: {fn.name}")
    assert not wrong
