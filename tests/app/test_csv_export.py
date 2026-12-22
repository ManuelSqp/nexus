"""5.152.0: matches, rank and aim trainer runs as CSV for a time range (stats/csvexport.py, web/csvexport.py)."""
import csv
import io
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import setup_admin  # noqa: E402

from nexus import demo, docstore  # noqa: E402
from nexus.stats import csvexport as cx  # noqa: E402


def test_ranges():
    t = date(2026, 12, 22)
    assert cx.bounds("30", today=t) == (date(2026, 11, 23), t) and cx.bounds("all", today=t) == (None, None)
    assert cx.bounds("own", "2026-12-10", "2026-12-01") == (date(2026, 12, 1), date(2026, 12, 10))         # the wrong way round
    assert cx.bounds("own", "2026-12-10", "") == (date(2026, 12, 10), None) and cx.bounds("own", "nonsense", "x") == (None, None)
    xs = ["2026-12-01T10:00:00", "2026-12-05T23:59:00", "", "2026-12-09T00:00:00"]
    assert [x for _, x in cx.within(xs, lambda x: x, date(2026, 12, 1), date(2026, 12, 5))] == [xs[1], xs[0]]


def test_a_cell_never_runs_as_a_formula():
    s = cx.text(["a", "b"], [["=HYPERLINK(1)", -5], ["x;y", 'q"z']], semicolon=True)
    assert s.startswith("\ufeff") and "'=HYPERLINK(1);-5" in s and '"x;y";"q""z"' in s


def _rows(r):
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"], r.data[:200]
    return list(csv.DictReader(io.StringIO(r.get_data(as_text=True).lstrip("\ufeff"))))


def test_download(app):
    c = setup_admin(app)
    ext = app.extensions["nexus"]
    store, sr = ext["store"], ext["stats"]
    tid = demo.create(store, sr, store.user_by_name("manuel").id, seed=1)
    pid = store.team(tid).member_list[0]["pid"]
    n = len(sr.games(pid).rows())
    url = f"/profiles/{pid}/export.csv"
    rows = _rows(c.get(url + "?range=all"))
    assert len(rows) == n and list(rows[0]) == cx.MATCH and rows[0]["date"] >= rows[-1]["date"] and rows[0]["result"] in ("win", "loss")
    assert int(rows[0]["attack_rounds"]) == 12 and float(rows[0]["headshot_pct"]) < 60
    few = _rows(c.get(url + f"?range=own&from={rows[0]['date']}&to={rows[0]['date']}"))
    assert 0 < len(few) < n and {x["date"] for x in few} == {rows[0]["date"]}
    assert _rows(c.get(url + "?range=all&queue=premier")) == []
    team = _rows(c.get(url + f"?range=all&team={tid}"))
    assert len({x["player"] for x in team}) == 5 and len(team) > n
    docstore.write(sr.games(pid).path.parent / "trainer.json", {"runs": [{"s": "nope", "score": 50, "t": 1_790_000_000, "acc": 0.75, "sec": 45}]})
    assert _rows(c.get(url + "?what=aim&range=all"))[0]["accuracy_pct"] == "75.0"
    assert c.get(url + "?what=rank&range=30").status_code == 200 and c.get(url + "?what=secrets").status_code == 400
    assert c.get(url + "?team=9999").status_code == 404 and app.test_client().get(url).status_code in (302, 401)
    assert 'id="csv"' in c.get(f"/profiles/{pid}/stats").get_data(as_text=True)
