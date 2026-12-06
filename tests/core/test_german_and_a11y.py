"""5.40: the German pass (texts that stayed English on the pages; number markers that never matched) and the
accessibility pass (every form control has a name; faint text with enough contrast)."""
import json
import re
from pathlib import Path

from nexus import i18n

ROOT = Path(__file__).parents[2]
MARK = re.compile(r"#(?![A-Za-z])")


def test_number_markers_match():
    """A text with numbers is found by its #-form; its German must have as many # (not glued to letters: "#er")."""
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    bad = [k for k, v in de.items() if MARK.search(k) and len(MARK.findall(k)) != len(MARK.findall(v))]
    assert not bad, bad[:5]


def test_pages_texts():
    c = i18n.catalog("de")
    for en, want in (("Range wall: 5-bullet bursts, then 10-bullet sprays with Vandal and Phantom, pulling down. Then the same on a strafing bot at close range.", "Bursts mit 5 Kugeln"),
                     ("adv1ce: no answer yet", "adv1ce: noch keine Antwort"), ("adv1ce is our IGL", "adv1ce ist unser IGL"),
                     ("The stage ends on Sun 06.12.", "Die Stage endet am"), ("0 games this month, 0 in November.", "im November"),
                     ("No reports for adv1ce yet.", "Noch keine Reports für adv1ce."),
                     ("A team needs exactly 5 starters for comps (now 1).", "genau 5 Stammspieler (jetzt 1)")):
        assert want in c.text(en), (en, c.text(en))


def test_labels_and_contrast():
    ui = (ROOT / "nexus/web/static/ui.js").read_text()
    assert "function tieLabels(root)" in ui and "l.htmlFor = c.id;" in ui and "window.nexusTieLabels = tieLabels;" in ui
    css = (ROOT / "nexus/web/static/app.css").read_text()
    assert "--faint:#7d899c;" in css and "--faint:#636e80;" in css
    assert 'aria-label="Queue"' in (ROOT / "nexus/web/templates/profile.html").read_text()


def test_version():
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 40, 0)
    assert "## 5.40.0" in (ROOT / "CHANGELOG.md").read_text()
