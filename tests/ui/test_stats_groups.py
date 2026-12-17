"""5.122: the Stats tabs in three topics, and the API-key banner only where games are loaded."""
import json

from helpers import setup_admin

from nexus import demo


def test_stats_topics_and_banner(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    demo.create(store, app.extensions["nexus"]["stats"], store.user_by_name("manuel").id, seed=1)
    pid = json.loads(store.get("demo"))["pids"][0]
    store.set("henrik_api_key", "")                                                  # no key: the banner shows
    page = c.get(f"/profiles/{pid}/stats").data.decode()
    tabs = page[page.index('<nav class="ptabs" aria-label="Stats &amp; maps">'):]
    tabs = tabs[:tabs.index("</nav>")]
    assert "Rank &amp; progress" in tabs and "Badges" in tabs and "Deaths" not in tabs and "Experiments" not in tabs
    assert "No HenrikDev API key yet" in page                                        # Stats loads games
    deaths = c.get(f"/profiles/{pid}/deaths").data.decode()
    assert 'aria-label="Round review"' in deaths and "Week reel" in deaths and "No HenrikDev API key yet" not in deaths
    assert 'aria-label="Improve"' in c.get(f"/profiles/{pid}/experiments").data.decode()
    assert "No HenrikDev API key yet" in c.get("/").data.decode()


def test_phone_css_in_place():
    """5.129: tab rows scroll sideways on a phone instead of breaking onto a second line."""
    from pathlib import Path
    import nexus.web as web
    css = (Path(web.__file__).parent / "static" / "app.css").read_text()
    assert ".ptabs,.subtabs{flex-wrap:nowrap;overflow-x:auto" in css
