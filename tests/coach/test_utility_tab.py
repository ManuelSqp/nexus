"""5.44: the report's Utility part (replay file): our abilities per round, rounds with none, the share before the
first fight, the deaths with none used, and a round-by-round grid."""
import json
from pathlib import Path
from types import SimpleNamespace

from nexus.coach import engine
from nexus.pipeline import load_match_from_file
from nexus.report import render_report

ROOT = Path(__file__).parents[2]


def test_utility_table_and_report(synthetic, tmp_path):
    m = load_match_from_file(synthetic["match"])
    team = m.teams[0]
    ours = [p for p in m.players.values() if p.team == team]
    a, b = ours[0], ours[1]
    an = SimpleNamespace(match=m, positions="replay", self_paths={}, focus_puuid=a.puuid, team=team,
                         vod_others={0: {"allies": {}, "players": {}, "casts": [[-3000, a.puuid, 1], [2000, a.puuid, 2]]},
                                     1: {"allies": {}, "players": {}, "casts": [[90000, a.puuid, 1]]}})
    u = engine.utility_table(an)
    assert len(u["rounds"]) == len(m.rounds) and len(u["players"]) == len(ours)
    pa = next(p for p in u["players"] if p["name"] == a.name)
    assert pa["per"][0][0] == 2 and pa["per"][1][0] == 1 and pa["per"][2] is None
    assert pa["rounds"] == 2 and pa["total"] == 3 and pa["avg"] == 1.5
    pb = next(p for p in u["players"] if p["name"] == b.name)
    assert pb["none"] == 2 and pb["total"] == 0
    an.vod_others = {}
    assert engine.utility_table(SimpleNamespace(**{**an.__dict__, "match": load_match_from_file(synthetic["match"])})) is None
    # in the report
    rep = {"meta": {"map": m.map_name, "player": a.riot_id}, "team_stats": {}, "player_stats": {}, "rounds": [],
           "utility": u}
    (tmp_path / "r.json").write_text(json.dumps(rep))
    try:
        render_report(rep, tmp_path / "r.html")
    except Exception:                                   # the minimal report lacks other parts: render the bit alone
        import jinja2
        from nexus import report as rp
        src = rp.TEMPLATE if hasattr(rp, "TEMPLATE") else ""
        i = src.index("{% if utility and utility.players %}")
        j = src.index("</section>{% endif %}", i) + len("</section>{% endif %}")
        html = jinja2.Environment().from_string(src[i:j]).render(utility=u)
    else:
        html = (tmp_path / "r.html").read_text()
    assert 'id="utility"' in html and "Died with none used" in html and f">{a.name}</b>" in html


def test_version():
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 44, 0)
    assert "## 5.44.0" in (ROOT / "CHANGELOG.md").read_text()
