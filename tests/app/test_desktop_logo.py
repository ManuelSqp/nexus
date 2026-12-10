"""The desktop app's icon matches the web app's (amber over coral diamond on the dark square)."""
import pytest

pytest.importorskip("PIL")
logo = pytest.importorskip("nexus_desktop.app").logo


def test_logo_is_the_current_one():
    img = logo(256)
    assert img.size == (256, 256)
    top, bottom, corner, edge = img.getpixel((128, 80)), img.getpixel((128, 176)), img.getpixel((1, 1)), img.getpixel((20, 128))
    assert top[:3] == (244, 183, 64) and bottom[:3] == (239, 106, 91)
    assert corner[3] == 0 and edge[:3] == (18, 24, 34)
