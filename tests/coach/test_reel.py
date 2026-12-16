"""5.116: the week reel."""
import json
from datetime import datetime, timedelta, timezone

from helpers import add_profile, setup_admin

from nexus.pipeline import load_match_from_file
from nexus.stats import games, reel


def test_week_picks_and_clips(app, synthetic, tmp_path):
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    row = dict(games.row_from_match(m, me.puuid, None), queue="competitive")
    when = datetime.fromisoformat(row["started_at"].replace("Z", "+00:00"))
    cache = app.extensions["nexus"]["store"].data_dir / "cache"
    rep = tmp_path / "report.json"
    rep.write_text(json.dumps({"rounds": [{"number": r.index + 1, "vod": {"start": 100.0 + 120 * r.index}} for r in m.rounds]}))
    d = reel.week([row], cache, me.puuid, load_match_from_file, when - timedelta(days=1), when + timedelta(days=1),
                  job_for=lambda mid: ("job1", rep), uv_for=lambda mid, name: (lambda x, y: (0.5, 0.5)))
    assert d["games"] == 1 and len(d["deaths"]) <= reel.DEATHS and len(d["plays"]) <= reel.PLAYS
    assert d["deaths"] == sorted(d["deaths"], key=lambda x: -x["value"]) and all(x["value"] >= reel.MIN_COST for x in d["deaths"])
    some = (d["deaths"] + d["plays"])[0]
    assert some["clip"]["job"] == "job1" and some["clip"]["n"] == reel.CLIP_S and some["dots"] and some["why"]
    nothing = reel.week([row], cache, me.puuid, load_match_from_file, when + timedelta(days=2), when + timedelta(days=9))
    assert nothing["games"] == 0 and not nothing["deaths"]
    s, u = reel.bounds(1, datetime(2026, 12, 16, tzinfo=timezone.utc))
    assert (u - s).days == 7 and u.day == 9


def test_page(app, synthetic):
    c = setup_admin(app)
    pid = add_profile(c)
    assert c.get(f"/profiles/{pid}/reel").status_code == 200
    page = c.get(f"/profiles/{pid}/reel?back=1").data.decode()
    assert "Week reel" in page and "Week after" in page
