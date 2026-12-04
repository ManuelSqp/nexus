"""5.19: in the drills on maps the enemies shoot back, Iron to Radiant (their reaction, aim, how often they hit and
how many headshots), and two more ways to peek: strafe (ADAD at the corner) and rush."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_3d_comments_utility import _replay  # noqa: E402
from test_game_files import _game_app  # noqa: E402
from test_general_drills import _spots  # noqa: E402
from helpers import add_profile, setup_admin  # noqa: E402,F401

from nexus.stats import drills as dr  # noqa: E402
from nexus.web import drills as wd  # noqa: E402

ROOT = Path(__file__).parents[2]
STATIC = ROOT / "nexus/web/static"
GF = STATIC / "gunfeel.js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(not NODE, reason="needs node")


def run(code: str):
    out = subprocess.run([NODE, "-e", f"const GF = require({json.dumps(str(GF))});\n{code}"], capture_output=True,
                         text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
def test_their_skill():
    got = run("""
      const ranks = Object.keys(GF.SKILLS), c = (k, x) => GF.botHitChance(k, x);
      console.log(JSON.stringify({
        ranks, react: Object.fromEntries(ranks.map(k => [k, GF.SKILLS[k].react])),
        close: ranks.map(k => c(k, {dist: 10})), far: c('gold', {dist: 40}), runningYou: c('gold', {dist: 10, you: 6.75}),
        runningHim: c('gold', {dist: 10, him: 6.75, gun: 'Vandal'}), walkingHim: c('gold', {dist: 10, him: 1.5, gun: 'Vandal'}),
        spray: [0, 2, 3, 8].map(n => c('gold', {dist: 10, n})), sprayRad: c('radiant', {dist: 10, n: 8}) / c('radiant', {dist: 10}),
        sprayIron: c('iron', {dist: 10, n: 8}) / c('iron', {dist: 10}),
        head: GF.botShot('radiant', {dist: 10}, () => 0), miss: GF.botShot('radiant', {dist: 10}, () => 0.999),
        next: [GF.botNext('Vandal', 9.75, 8), GF.botNext('Vandal', 9.75, 30), GF.botNext('Sheriff', 4, 5)]}));
    """)
    assert got["ranks"] == list(dr.SKILLS)
    assert got["react"] == {k: v[1] for k, v in dr.SKILLS.items()}                   # the page and the drill agree
    close = got["close"]
    assert all(a < b for a, b in zip(close, close[1:])) and abs(close[3] - 0.5) < 1e-9   # better ranks hit more
    assert got["far"] < close[3] and got["runningYou"] < close[3] and got["runningHim"] < 0.2 * close[3]
    assert got["walkingHim"] == close[3]                                             # walking: as accurate as standing
    sp = got["spray"]
    assert sp[0] == sp[1] and sp[2] < sp[1] and sp[3] < sp[2] and got["sprayIron"] < got["sprayRad"] < 1   # bullets 1-3: as good
    assert got["head"] == "head" and got["miss"] is None
    assert abs(got["next"][0] - 1 / 9.75) < 1e-9 and got["next"][1] > 0.3 and got["next"][2] > 0.3   # spray close, tap far


def test_peeks_and_skill_on_the_server():
    assert wd.PEEKS[-2:] == ("strafe", "rush")
    assert set(dr.FIGHT_MODES) == {"hold", "attack", "clear", "entry", "retake", "postplant"}
    assert list(dr.SKILLS)[0] == "iron" and list(dr.SKILLS)[-1] == "radiant"


def test_play_with_a_skill(app, synthetic):  # noqa: F811
    _replay(app, synthetic)
    _game_app(app, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/aim/maps").data.decode()
    assert '"skills": [["iron", "Iron"]' in page and '"fight": ["hold", "attack"' in page
    a = _spots(c, pid)["angles"][0]

    def boot(mode, q):
        r = c.get(f"/profiles/{pid}/aim/play/{mode}/testmap/{a['id']}?{q}")
        assert r.status_code == 200
        return json.loads(r.data.decode().split("window.NEXUS_MAP3D = ", 1)[1].split(";</script>", 1)[0])
    o = boot("hold", "skill=radiant&diff=easy&styles=strafe,rush")["opts"]
    assert o["skill"] == "radiant" and o["skill_name"] == "Radiant" and o["react"] == 0.22 and o["styles"] == ["strafe", "rush"]
    assert boot("hold", "skill=godlike&diff=pro")["opts"] | {} == boot("hold", "diff=pro")["opts"] | {}
    o = boot("hold", "diff=pro")["opts"]
    assert o["skill"] == "" and o["react"] == 0.3                                    # no skill: the classic drill
    assert boot("track", "skill=gold")["opts"]["skill"] == ""                        # tracking: he doesn't shoot


def test_scripts():
    js = (STATIC / "drill.js").read_text()
    for x in ("const SKILL = GF && O.skill && GF.SKILLS[O.skill]", "const react = SKILL ? GF.SKILLS[SKILL].react : O.react || 0.6;",
              "function fire(f)", "if (SKILL) { if (fire(f)) break; continue; }", "GF.botShot(SKILL, {dist, you: speed(), him,",
              "S.hp -= dmg;", "style === 'strafe'", "style === 'rush'", "out.hp_left = median(S.hpLeft);", "'They shot back'",
              "f.nextShot = null; f.spray = 0;"):
        assert x in js, x
    aj = (STATIC / "aim_maps.js").read_text()
    for x in ("function skillPick()", "if (FIGHT.has(tab) && g.skill) o.set('skill', g.skill);", "t.id === 'am-g-skill'",
              "strafe: 'Strafe peek', rush: 'Rush'"):
        assert x in aj, x
    assert 'id="dr-hurt"' in (ROOT / "nexus/web/templates/drill_view.html").read_text()


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("They shoot back", "They shot back", "Strafe peek", "Rush", "Headshot: he got you", "react in",
              "Health left when you won", "without a scratch", "No: they get you after their reaction time (classic)",
              "Iron", "Radiant", "Pick a rank and they fire their guns at you."):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 19, 0)
    assert "## 5.19.0" in (ROOT / "CHANGELOG.md").read_text()
