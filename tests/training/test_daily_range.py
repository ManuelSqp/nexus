"""5.47: the daily range challenge (the same map, settings and enemies for everyone today, with a table of your
players' and teammates' best session) and the range session replayed from above."""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import _replay  # noqa: E402
from test_game_files import _game_app  # noqa: E402
from helpers import add_profile, setup_admin  # noqa: E402,F401

from nexus.stats import drills as dr  # noqa: E402

ROOT = Path(__file__).parents[2]


def test_daily_is_the_same_for_everyone():
    day = datetime.date(2026, 12, 6)
    a = dr.daily(["Bind", "Ascent", "Haven"], day)
    assert a == dr.daily(["Haven", "Bind", "Ascent", "Bind"], day)          # order and doubles don't matter
    assert a["map"] in ("Bind", "Ascent", "Haven") and a["seed"] > 0 and a["day"] == "2026-12-06"
    assert a["id"] == dr.DAILY_ID and dr.DAILY_ID.startswith("r-") and len(dr.DAILY_ID) == 12
    seeds = {dr.daily(["Ascent"], day + datetime.timedelta(days=i))["seed"] for i in range(10)}
    assert len(seeds) == 10                                                  # a new challenge each day
    assert dr.daily([], day) is None
    assert set(dr.DAILY["roles"]) <= set(dr.RANGE_ROLES) and dr.DAILY["secs"] in dr.RANGE_SECS
    assert dr.DAILY["skill"] in dr.SKILLS and dr.DAILY["gun"] in dr.GUNS and dr.DAILY["side"] in dr.SIDEARMS


def test_daily_score():
    runs = [{"at": 1, "reps": [0.5, 0.7, 0.9], "detail": {"kills": 3, "deaths": 2}},
            {"at": 2, "reps": [0.6, 0.8, 1.0], "detail": {"kills": 3, "deaths": 0}},
            {"at": 3, "reps": [0.4], "detail": {"kills": 1, "deaths": 0}}]
    assert dr.daily_score(runs) == {"kills": 3, "deaths": 0, "ttk": 0.8, "at": 2}
    assert dr.daily_score([{"at": 5, "reps": [0.3, 0.5]}]) == {"kills": 2, "deaths": 0, "ttk": 0.5, "at": 5}
    assert dr.daily_score([]) is None


def test_daily_page_and_board(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    _game_app(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/aim/maps").data.decode()
    assert 'id="am-daily"' in page and "Today's range challenge" in page and f"/profiles/{pid}/aim/daily" in page
    assert "Nobody from your teams played it yet today." in page
    r = c.get(f"/profiles/{pid}/aim/daily")
    assert r.status_code == 200
    b = json.loads(r.data.decode().split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])
    dy = dr.daily(["Testmap"], datetime.date.today())
    assert b["mode"] == "range" and b["map"] == "Testmap" and b["drill"]["id"] == dr.DAILY_ID
    assert b["opts"]["seed"] == dy["seed"] and b["opts"]["secs"] == 60 and b["opts"]["bots"] == 3 and b["opts"]["skill"] == "gold"
    assert b["gun"]["name"] == dy["gun"] and b["sidearm"]["name"] == "Classic"        # 5.50: the gun of the day
    r = c.post(b["runs_api"], json={"kind": "range", "reps": [0.5, 0.7], "detail": {"kills": 2, "deaths": 1}})
    assert r.status_code == 200
    page = c.get(f"/profiles/{pid}/aim/maps").data.decode()
    sec = page.split('id="am-daily"', 1)[1].split("</section>", 1)[0]
    assert '<span class="you">you</span>' in sec and "<td>2</td><td>1</td><td>0.70 s</td>" in sec
    # the normal range: a seed of its own (5.50: to send as a challenge), and strict stopping now gets there
    b = json.loads(c.get(f"/profiles/{pid}/aim/range/testmap?strict=1").data.decode()
                   .split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])
    assert b["opts"]["seed"] != dy["seed"] and b["opts"]["strict"] is True


def test_daily_without_maps(app):
    c = setup_admin(app)
    pid = add_profile(c)
    r = c.get(f"/profiles/{pid}/aim/daily")
    assert r.status_code == 302 and r.headers["Location"].endswith("#am-range")


def test_script():
    js = (ROOT / "nexus/web/static/drill.js").read_text()
    for x in ("let rnd = Math.random;", "const pick = a => a[Math.floor(rnd() * a.length)];",
              "if (O.seed) rnd = seeded((O.seed + S.range.n * 7919) | 0);", "function rangeRecord()",
              "rec.me.push([S.t, S.me.x, S.me.z, S.yaw, S.me.y]);", "function replayView(host, rec, marks, title)",
              "const to = V().plan(bg.getContext('2d'), box, W, H, y);",
              "at: zoneOf(p[0], p[1], p[2]), t: S.t});"):
        assert x in js, x
    m3 = (ROOT / "nexus/web/static/map3d.js").read_text()
    assert "function drawPlan(g, box, W, H, y)" in m3 and "plan: drawPlan," in m3


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Today's range challenge", "Play today's challenge", "Median time to kill", "The session from above",
              "Nobody from your teams played it yet today.",
              "You yellow, your enemies red; green dots your kills, red crosses where you died."):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 47, 0)
    assert "## 5.47.0" in (ROOT / "CHANGELOG.md").read_text()
