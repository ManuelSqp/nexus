"""Weapon stats (stats/weapons.py): rounds, round win, kills per round and headshot share per weapon."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, setup_admin  # noqa: E402

from nexus.pipeline import load_match_from_file  # noqa: E402
from nexus.stats import games, weapons  # noqa: E402


def test_by_weapon_sums_and_filters():
    rows = [{"weapons": {"Vandal": [6, 4, 6, 3, 6, 1], "Sheriff": [2, 0, 1, 1, 1, 0]}},
            {"weapons": {"Vandal": [4, 1, 2, 1, 4, 0], "Sheriff": [2, 1, 1, 0, 0, 0]}}, {}]
    out = weapons.by_weapon(rows, min_rounds=4)
    assert [w["weapon"] for w in out] == ["Vandal", "Sheriff"]
    v = out[0]
    assert v["rounds"] == 10 and v["wr"] == 0.5 and v["kpr"] == 0.8 and abs(v["hs"] - 4 / 15) < 1e-9
    assert weapons.by_weapon(rows)[0]["weapon"] == "Vandal" and len(weapons.by_weapon(rows)) == 1   # Sheriff: 4 rounds


def test_rows_count_every_round_with_a_weapon(synthetic):
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    row = games.row_from_match(m, me.puuid, None)
    with_weapon = [r for r in m.rounds if r.stats.get(me.puuid) and r.stats[me.puuid].weapon]
    assert sum(v[0] for v in row["weapons"].values()) == len(with_weapon)
    assert sum(v[2] for v in row["weapons"].values()) == sum(r.stats[me.puuid].kills for r in with_weapon)


def test_stats_page_shows_them(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    m = load_match_from_file(synthetic["match"])
    full = games.row_from_match(m, m.find_player("adv1ce", "LFT").puuid, None)
    full["weapons"] = {"Vandal": [12, 7, 9, 5, 10, 1]}
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "2026-12-10T18:00:00+00:00",
                                                      "puuid": "", "games": {full["match_id"]: full}})
    page = c.get(f"/profiles/{pid}/stats").data.decode()
    assert 'id="weapons"' in page and "<td>Vandal</td>" in page and "0.75" in page and "31" in page
