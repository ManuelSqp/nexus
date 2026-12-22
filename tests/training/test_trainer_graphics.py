"""5.159.1: the aim trainer keeps away from the drawing mode that made some AMD drivers freeze, and survives a driver restart."""
from pathlib import Path

STATIC = Path(__file__).parents[2] / "nexus" / "web" / "static"


def test_no_canvas_goes_past_the_compositor():
    for f in STATIC.rglob("*.js"):
        assert "desynchronized: true" not in f.read_text(encoding="utf-8"), f.name


def test_a_driver_restart_is_handled():
    js = (STATIC / "trainer.js").read_text(encoding="utf-8")
    for part in ("webglcontextlost", "webglcontextrestored", "Your graphics driver restarted", "act === 'redo'"):
        assert part in js, part
