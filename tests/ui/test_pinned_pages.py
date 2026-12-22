"""5.153.0: pages pinned to the top of the menu."""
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
