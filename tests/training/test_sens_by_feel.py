"""5.162.0: the second sens finder, by feel (the PSA method): seven steps, each closer together."""
import time

import pytest
from helpers import add_profile, setup_admin

from nexus.stats import psa

SCORES = [[0.8, 1.0]] * 7


def test_the_steps_are_the_psa_methods():
    # a worked example of the method: from 1, low, high, high, low, high, high, low
    picks = ["low", "high", "high", "low", "high", "high", "low"]
    assert psa.pair(1, 0) == (0.5, 1.5) and [round(psa.result(1, picks[:i]), 3) for i in range(1, 8)] == \
        [0.75, 0.938, 1.125, 0.956, 1.052, 1.104, 1.077]
    assert psa.result(0.35, ["same"] * 7) == 0.35                              # nothing to choose: stay


@pytest.mark.parametrize("liked", [0.15, 0.25, 0.35, 0.5, 0.8])
def test_someone_who_likes_one_sens_ends_near_it(liked):
    m, picks = 0.35, []
    for i in range(7):
        lo, hi = psa.pair(m, i)
        picks.append("low" if abs(lo - liked) < abs(hi - liked) else "high")
        m = psa.result(0.35, picks)
    assert abs(m / liked - 1) < 0.1


def test_what_the_page_sends_is_checked():
    ok = {"base": 0.4, "picks": ["high", "same", "low", "high", "high", "low", "same"], "scores": SCORES, "sens": 99}
    r = psa.clean(ok)
    assert r["sens"] == round(psa.result(0.4, ok["picks"]), 3) and r["aim"] == [3, 5]
    for bad in (None, [], {}, {**ok, "base": "x"}, {**ok, "base": 0}, {**ok, "picks": ["high"] * 6}, {**ok, "picks": ["up"] * 7},
                {**ok, "picks": [["low"]] * 7}):
        assert psa.clean(bad) is None
    assert "aim" not in psa.clean({**ok, "scores": "x"}) and psa.clean({**ok, "scores": [[1], None, "ab", [2, 3], [True], {}, 1]})["aim"] == [0, 0]


def test_the_newest_results_together_and_against_the_measured_one():
    now = time.time()
    xs = [{"sens": s, "t": now - a * 86400, "d": "2026-12-20"} for s, a in ((9, 100), (8, 60), (.4, 5), (.4, 4), (.4, 3), (.2, 2), (.2, 1))]
    r = psa.summary(xs, now)
    assert r["n"] == 5 and (r["low"], r["high"]) == (.2, .4) and .29 < r["sens"] < .31 and r["last"][0] == {"sens": .2, "d": "20.12.2026"}
    assert psa.summary([]) is None and psa.compare(r, None) == ""
    assert psa.compare(r, {"low": .28, "high": .35}) == "agree" and psa.compare(r, {"low": .4, "high": .5}) == "differ"


def test_a_test_is_kept_and_shown(app):
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert 'data-finder="psa"' in page and "tests by feel together" not in page and '"psa_steps": [0.5, 0.5, 0.4, 0.3, 0.2, 0.1, 0.05]' in page
    body = {"base": 0.4, "picks": ["low"] + ["same"] * 6, "scores": SCORES}
    assert c.post(f"/profiles/{pid}/trainer/psa", json={"base": 1}).status_code == 400
    r = c.post(f"/profiles/{pid}/trainer/psa", json=body).get_json()
    assert r["ok"] and r["this"] == 0.3 and r["aim"] == [0, 1] and r["measured"] is None and r["n"] == 1
    assert c.post(f"/profiles/{pid}/trainer/psa", json={**body, "picks": ["same"] * 7}).get_json()["n"] == 2
    page = c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert "Your last 2 tests by feel together" in page and "0.300 (" in page and "Do a sens finder test above too" in page


def test_the_measured_result_doesnt_change(app):
    from test_sens_from_parts import _session
    c = setup_admin(app)
    pid = add_profile(c)
    s = _session()
    before = c.post(f"/profiles/{pid}/trainer/sens", json={"base": s["base"], "mode": "standard", "tests": s["tests"]}).get_json()
    r = c.post(f"/profiles/{pid}/trainer/psa", json={"base": 3, "picks": ["high"] * 7, "scores": SCORES}).get_json()
    assert r["measured"] == before["sens"] and r["compare"] == "differ"
    page = c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert "The two differ:" in page and f"<b>{before['sens']:.3f}</b>" in page


def _live(c, pid, **data):
    return c.post(f"/profiles/{pid}/trainer/psa/live", data=data)


def test_in_valorant_itself(app):
    c = setup_admin(app)
    pid = add_profile(c)
    url = f"/profiles/{pid}/trainer/psa"
    assert "Your sens in VALORANT now" in c.get(url).get_data(as_text=True)
    assert _live(c, pid, do="start", base="nan").status_code == 400 and _live(c, pid, do="start").status_code == 400
    assert _live(c, pid, do="a", step=1).status_code == 302                    # nothing under way: nothing happens
    _live(c, pid, do="start", base="0.4")
    page = c.get(url).get_data(as_text=True)
    assert "Step 1 of 7" in page and "0.200" in page and "0.600" in page
    _live(c, pid, do="same", step=1)
    _live(c, pid, do="same", step=1)                                           # a double click counts once
    assert "Step 2 of 7" in c.get(url).get_data(as_text=True)
    assert "Go on in VALORANT · step 2 of 7" in c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    _live(c, pid, do="back", step=2)
    page = c.get(url).get_data(as_text=True)
    a = "a" if page.index("0.200") < page.index("0.600") else "b"              # the slower one, wherever it stands
    _live(c, pid, do=a, step=1)
    assert "0.150" in c.get(url).get_data(as_text=True)                         # the middle is 0.3 now
    for i in range(2, 7):
        _live(c, pid, do="same", step=i)
    r = _live(c, pid, do="same", step=7)
    assert r.headers["Location"].endswith("?done=1")
    page = c.get(r.headers["Location"]).get_data(as_text=True)
    assert "This feels best to you" in page and "0.300" in page
    assert "Your last test by feel" in c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    _live(c, pid, do="start", base="0.4")
    _live(c, pid, do="stop", step=1)
    assert "Your sens in VALORANT now" in c.get(url).get_data(as_text=True)


def test_an_old_live_test_is_over():
    live = psa.live_start(0.4, "low")
    assert psa.live_view(live)["a"] == 0.2 and psa.live_view(live, live["t"] + 13 * 3600) is None and psa.live_view(None) is None


def test_someone_else_cant_touch_it(app):
    c = setup_admin(app)
    pid = add_profile(c)
    assert app.test_client().get(f"/profiles/{pid}/trainer/psa").status_code in (302, 401, 403)


def test_values_you_only_try_out_arent_a_sens_change(app):
    from helpers import ADMIN_PW

    from nexus.stats import setupchanges as sc
    from test_game_settings import game
    c = setup_admin(app)
    pid = add_profile(c)
    anon = app.test_client()
    tok = anon.post("/api/companion/login", json={"username": "manuel", "password": ADMIN_PW, "device": "PC"}).get_json()["token"]

    def send(sens):
        body = game(floats={"MouseSensitivity": sens, "MouseSensitivityZoomed": 1.0})
        assert anon.post(f"/api/companion/players/{pid}/game-settings", json=body, headers={"Authorization": f"Bearer {tok}"}).status_code == 200
        return [x["sens"] for x in sc.read(app.extensions["nexus"]["store"].profile_dir(pid) / "stats")]
    assert send(0.4) == [0.4]
    _live(c, pid, do="start", base="0.4")
    assert send(0.2) == [0.4] and send(0.6) == [0.4]
    _live(c, pid, do="stop", step=1)
    assert send(0.35) == [0.4, 0.35]
