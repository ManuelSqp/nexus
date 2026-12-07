"""5.35: the practice range, more: jiggle, crouch and jump peeks and late swings; strict stopping (a hit while you
move does nothing); your crosshair when each enemy showed up; your kills and deaths on the minimap and by place."""
import json
from pathlib import Path

from nexus.stats import drills as dr

ROOT = Path(__file__).parents[2]
JS = ROOT / "nexus" / "web" / "static" / "drill.js"


def test_settings():
    o = dr.range_opts({"roles": "jiggle,late,crouch,jump,nope", "strict": "1"})
    assert o["roles"] == ["jiggle", "late", "crouch", "jump"] and o["strict"] is True
    assert dr.range_opts({"strict": "yes"})["strict"] is False


def test_script():
    js = JS.read_text()
    for x in ("const late = role === 'late' ? 1 + rnd() * 1.5 : 0;",
              "peekPath(P, role === 'peek' || role === 'late' ? 'wide' : role, at + late)",
              "if (hit && RANGE && O.strict && sp > ACCURATE) { hit = null; S.range.moving = (S.range.moving || 0) + 1; }",
              "S.range.marks.push({k: 'kill', x: p[0], z: p[2], at: zoneOf(p[0], p[1], p[2]), t: S.t});",
              "S.range.marks.push({k: 'death', x: S.me.x, z: S.me.z, at: zoneOf(S.me.x, S.me.y, S.me.z), t: S.t});",
              "if (RANGE && S.range) {                   // 5.35: your kills (green) and deaths (red) on the minimap",
              "'postplant', 'range'].includes(MODE)", "function rangePlaces(k)"):
        assert x in js, x


def test_form(app, synthetic):  # noqa: F811
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    from helpers import add_profile, prepare_data, setup_admin
    prepare_data(app.extensions["nexus"]["store"].data_dir, synthetic)
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/aim/maps").data.decode()
    if 'id="am-range"' in page:
        for x in ('value="jiggle"', 'value="late"', 'name="strict" value="1"'):
            assert x in page, x


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("jiggle peeks", "crouch peeks", "jump peeks", "late swings", "Strict stopping", "Where",
              "On the minimap: green your kills, red where you died.", "hits did nothing: you were still moving",
              "Every hit was from standing still."):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 35, 0)
    assert "## 5.35.0" in (ROOT / "CHANGELOG.md").read_text()
