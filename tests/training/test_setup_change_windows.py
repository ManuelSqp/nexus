"""Your games around a sens change only count with that sens: two changes close together used to be mixed."""
from datetime import datetime, timedelta, timezone

from nexus.stats import setupchanges as sc

T0 = datetime(2026, 11, 1, tzinfo=timezone.utc)


def _at(day: float) -> float:
    return (T0 + timedelta(days=day)).timestamp()


def _rows(*acs: int) -> list[dict]:
    """One game a day, at noon of day 0, 1, 2 …"""
    return [{"match_id": str(i), "started_at": (T0 + timedelta(days=i, hours=12)).isoformat(), "acs": a, "kills": 1, "deaths": 1}
            for i, a in enumerate(acs)]


def _hist(*xs) -> list[dict]:
    return [{"at": _at(day), "sens": sens, "xh": xh, "xh_name": xh} for day, sens, xh in xs]


def _sides(e: dict) -> tuple:
    return e["before"]["games"], e["before"].get("acs"), e["after"]["games"], e["after"].get("acs")


def test_two_sens_changes_close_together_arent_mixed():
    rows = _rows(*[100] * 6, *[200] * 5, *[300] * 7)
    newest, first = sc.effects(_hist((-9, 0.4, "a"), (6, 0.32, "a"), (11, 0.48, "a")), rows)
    assert first["what"] == ["sens 0.4 → 0.32"] and _sides(first) == (6, 100, 5, 200) and first["enough"]
    assert newest["what"] == ["sens 0.32 → 0.48"] and _sides(newest) == (5, 200, 7, 300)


def test_still_at_most_fifteen_games_a_side():
    e, = sc.effects(_hist((-9, 0.4, "a"), (20, 0.3, "a")), _rows(*[100] * 20, *[200] * 20))
    assert _sides(e) == (15, 100, 15, 200)


def test_a_crosshair_change_doesnt_cut_a_sens_change_short():
    rows = _rows(*[100] * 6, *[200] * 5, *[300] * 7)
    xh, sens = sc.effects(_hist((-9, 0.4, "a"), (6, 0.3, "a"), (11, 0.3, "b")), rows)
    assert sens["what"] == ["sens 0.4 → 0.3"] and sens["after"]["games"] == 12
    assert xh["what"] == ["crosshair → b"] and _sides(xh) == (5, 200, 7, 300)      # not the games on the old sens


def test_values_nobody_played_with_are_left_out():
    rows = _rows(*[100] * 6, *[200] * 6)
    e, = sc.effects(_hist((-9, 0.4, "a"), (6.1, 0.2, "a"), (6.2, 0.6, "a"), (6.3, 0.3, "a")), rows)
    assert e["what"] == ["sens 0.4 → 0.3"] and _sides(e) == (6, 100, 6, 200)
    assert sc.effects(_hist((-9, 0.4, "a"), (6.1, 0.2, "a"), (6.2, 0.4, "a")), rows) == []     # tried and went back
