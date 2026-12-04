"""5.16: the old analysis (isolation, setups, the player's path, duel angles) reads its positions from the match
timeline. The outputs stayed identical (checked on synthetic matches before release); these tests pin the rules."""
from nexus import timeline
from nexus.analysis import core
from nexus.pipeline import load_match_from_file


def test_snapshot_rules(synthetic):
    m = load_match_from_file(synthetic["match"])
    tl = timeline.of(m)
    assert timeline.of(m) is tl                                  # built once per match
    r, tr = m.rounds[0], tl.rounds[0]
    k = r.kills[0]
    snap = tr.snapshot(k.t_round_ms / 1000)
    listed = {pl.puuid for pl in k.player_locations}
    assert listed <= set(snap) and k.victim in snap
    for pl in k.player_locations:                                # the snapshot's own entry wins, with its view
        assert (snap[pl.puuid].x, snap[pl.puuid].y, snap[pl.puuid].view) == (pl.x, pl.y, pl.view)
    if k.victim not in listed:
        assert (snap[k.victim].x, snap[k.victim].y) == (k.victim_x, k.victim_y) and snap[k.victim].view is None
    # replay or VOD samples never change a snapshot
    timeline.add_tracks(tl, "replay", {0: {p: [(k.t_round_ms / 1000, 1.0, 2.0)] for p in m.players}})
    assert tr.snapshot(k.t_round_ms / 1000) == snap
    timeline.add_tracks(tl, "replay", {0: {}})
    assert tl.sources.count("replay") == 1


def test_analysis_reads_the_timeline(synthetic, monkeypatch):
    m = load_match_from_file(synthetic["match"])
    r = m.rounds[0]
    before = core._death_infos(m, r)
    # take every teammate out of the timeline's snapshots: isolation has to follow
    monkeypatch.setattr(timeline.TRound, "snapshot", lambda self, t: {})
    after = core._death_infos(m, r)
    assert all(d.nearest_teammate_units is None for d in after)
    assert any(b.nearest_teammate_units is not None for b in before)
