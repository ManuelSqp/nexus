"""5.107: ValorantReplayParser as the backup reader. A tiny hand-made export in its NDJSON shape (the real check
against vrfkit was made on a full 13.09 match; see nexus/vrpread.py)."""
import gzip
import json

import pytest

from nexus import replayfile as rf
from nexus import vrpread

A, B = "aaaaaaaa-0000-0000-0000-000000000001", "bbbbbbbb-0000-0000-0000-000000000002"
MID = "1ada54ae-b1df-4b3a-953c-af379d3db158"


def _export(d):
    d.mkdir()
    (d / "manifest.json").write_text(json.dumps({"parse_status": "completed", "replay_build": "++Ares-Core+release-13.09",
                                                 "duration_ms": 90000}))
    ev = [
        {"type": "export_group_received", "time_ms": 8, "actor_net_guid": 30,
         "export_group_path": "/Game/GameModes/Bomb/BombPlayerState.BombPlayerState_C", "payload": {"Subject": A.upper()}},
        {"type": "export_group_received", "time_ms": 8, "actor_net_guid": 32,
         "export_group_path": "/Game/GameModes/Bomb/BombPlayerState.BombPlayerState_C", "payload": {"Subject": B}},
        {"type": "export_group_received", "time_ms": 9, "actor_net_guid": 40, "export_group_path": "/Game/GameModes/Bomb/BombGameState.BombGameState_C",
         "payload": {"MatchID": MID, "Level": "/Game/Maps/Triad/Triad_Art_A"}},
        {"type": "rpc_received", "time_ms": 67, "function_name": "ClientRoundStart", "payload": None},
        {"type": "export_group_received", "time_ms": 70, "actor_net_guid": 30,
         "export_group_path": "/Game/GameModes/Bomb/BombPlayerState.BombPlayerState_C", "payload": {"SpawnedCharacter": {"net_guid": 830}}},
        {"type": "valorant_footstep_received", "time_ms": 80, "character_net_guid": 1032, "subject": B},
        {"type": "rpc_received", "time_ms": 5000, "function_name": "BombPlantedRPC", "payload": {"PlantSite": 2}},
        {"type": "rpc_received", "time_ms": 7000, "function_name": "MulticastNotifyKilledEnemy",
         "payload": {"KilledCharacter": {"net_guid": 1032}, "KillerCharacter": {"net_guid": 830}, "MultikillLevel": 1}},
        {"type": "rpc_received", "time_ms": 40000, "function_name": "ClientRoundStart", "payload": None},
    ]
    (d / "events.ndjson").write_text("".join(json.dumps(e, separators=(",", ":")) + "\n" for e in ev))
    mv = []
    for t in range(0, 1000, 40):                           # 25 samples in 1 s -> one per 100 ms kept
        mv.append({"type": "remote_character_movement", "time_ms": t, "shooter_character_net_guid": 830,
                   "position": {"x": 100.04 + t, "y": -5.0, "z": 300.0}, "yaw": 90.0})
    mv.append({"type": "remote_character_movement", "time_ms": 50, "shooter_character_net_guid": 999,   # a drone
               "position": {"x": 1, "y": 1, "z": 1}, "yaw": 0})
    mv.append({"type": "remote_character_movement", "time_ms": 120, "shooter_character_net_guid": 1032,
               "position": {"x": -50000.0, "y": 0, "z": 0}, "yaw": 0})              # parked: left out
    (d / "movement.ndjson").write_text("".join(json.dumps(m, separators=(",", ":")) + "\n" for m in mv))
    return d


def test_extract_gives_vrfkits_shape(tmp_path):
    d = vrpread.extract(_export(tmp_path / "x"), "upload.vrf")
    assert d["match_id"] == MID and d["map_url"] == "/Game/Maps/Triad/Triad" and d["reader"] == "vrp"
    assert set(d["players"]) == {A, B} and d["rounds"] == [[0, 67], [1, 40000]]
    assert d["deaths"] == [[7000, A, B]] and d["spike"] == [["spikePlanted", 5000]]
    assert [p[0] for p in d["pos"][A]] == [0, 120, 200, 320, 400, 520, 600, 720, 800, 920]    # one per 100 ms
    assert d["pos"][A][0] == [0, 100.0, -5.0, 300.0, 90.0] and B not in d["pos"]
    assert d["casts"] == [] and d["effects"] == [] and d["format"] == rf.FORMAT


def test_ingest_falls_back_when_vrfkit_cant(tmp_path, monkeypatch):
    vrf = tmp_path / "up.vrf"
    vrf.write_bytes(b"\x01\x02\x03\x04" * 10)
    def no_vrfkit(*a, **k):
        raise rf.UnsupportedBuild("vrfkit can't read replays of 13.09 yet.", "++Ares-Core+release-13.09")
    monkeypatch.setattr(rf, "export", no_vrfkit)
    monkeypatch.setattr(vrpread, "available", lambda setting="": False)
    with pytest.raises(rf.UnsupportedBuild):                # no backup installed: the file is kept for later
        rf.ingest(vrf, tmp_path / "replays", tmp_path / "w", "vrfkit")
    monkeypatch.setattr(vrpread, "available", lambda setting="": True)
    monkeypatch.setattr(vrpread, "read", lambda v, w, setting="": vrpread.extract(_export(tmp_path / "e"), v.name))
    info = rf.ingest(vrf, tmp_path / "replays", tmp_path / "w", "vrfkit")
    assert info["match_id"] == MID and info["reader"] == "vrp" and info["deaths"] == 1
    assert rf.vrf_file(tmp_path / "replays", MID).is_file()
    with pytest.raises(rf.UnsupportedBuild):                # backup=False: only vrfkit (the upgrade path)
        rf.ingest(rf.vrf_file(tmp_path / "replays", MID), tmp_path / "replays", tmp_path / "w", "vrfkit", backup=False)

    def bad(v, w, setting=""):
        raise vrpread.VrpError("nope")
    monkeypatch.setattr(vrpread, "read", bad)
    with pytest.raises(rf.UnsupportedBuild):                # the backup can't either: vrfkit's error stands
        rf.ingest(rf.vrf_file(tmp_path / "replays", MID), tmp_path / "replays", tmp_path / "w", "vrfkit")


def test_backup_reads_are_read_again_with_vrfkit_once_it_changes(tmp_path, monkeypatch):
    rd = tmp_path / "replays"
    rd.mkdir()
    rf._write(rf.data_file(rd, MID), {"format": rf.FORMAT, "reader": "vrp", "match_id": MID, "pos": {A: [[0, 1, 1, 1, 0]]}})
    rf.vrf_file(rd, MID).write_bytes(b"vrf!")
    vk = tmp_path / "vrfkit"
    vk.write_text("v1")
    calls = []

    def fake_ingest(vrf, replays_dir, work_dir, vrfkit, keep_vrf=True, backup=True):
        calls.append(backup)
        rf._write(rf.data_file(rd, MID), {"format": rf.FORMAT, "match_id": MID, "casts": [[1]], "pos": {A: []}})
        return {}
    monkeypatch.setattr(rf, "ingest", fake_ingest)
    assert rf.upgrade_vrp_reads(rd, tmp_path / "w", str(vk)) == {"read": 1, "left": 0} and calls == [False]
    assert rf.upgrade_vrp_reads(rd, tmp_path / "w", str(vk)) == {"read": 0, "left": 0} and len(calls) == 1
    with gzip.open(rf.data_file(rd, MID), "rt") as f:
        assert "reader" not in json.load(f)


def test_paths_and_install_needs_dotnet(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXUS_VRP_HOME", str(tmp_path))
    monkeypatch.delenv("NEXUS_VRP", raising=False)
    monkeypatch.setattr(vrpread.shutil, "which", lambda name: None)
    assert vrpread.vrp_path() == "" and not vrpread.available()
    (tmp_path / "bin").mkdir()
    exe = tmp_path / "bin" / vrpread.EXE
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    assert vrpread.vrp_path() == str(exe) and vrpread.available()
    with pytest.raises(vrpread.VrpError, match="NET SDK"):
        vrpread.install()


def test_waiting_files_are_tried_again_when_only_the_backup_reader_changes(tmp_path, monkeypatch):
    """5.108.1: a new ValorantReplayParser (often first with a new patch) retries the waiting files too."""
    rd = tmp_path / "replays"
    vk = tmp_path / "vrfkit"
    vk.write_text("v1")
    commit = {"c": "aaaa111"}
    monkeypatch.setattr(vrpread, "available", lambda setting="": True)
    monkeypatch.setattr(vrpread, "installed_commit", lambda: commit["c"])
    up = tmp_path / "u.vrf"
    up.write_bytes(b"A" * 10)
    rf.keep_pending(up, rd, rf.UnsupportedBuild("x", "++Ares-Core+release-13.12"), vrfkit=str(vk))
    tries = []

    def ingest(*a, **k):
        tries.append(commit["c"])
        raise rf.UnsupportedBuild("x", "++Ares-Core+release-13.12")
    monkeypatch.setattr(rf, "ingest", ingest)
    rf.retry_pending(rd, tmp_path / "w", str(vk))
    assert tries == []                                      # nothing changed since the upload
    commit["c"] = "bbbb222"                                 # only the backup reader was updated
    rf.retry_pending(rd, tmp_path / "w", str(vk))
    rf.retry_pending(rd, tmp_path / "w", str(vk))
    assert tries == ["bbbb222"]                             # tried once with it
    monkeypatch.setattr(vrpread, "available", lambda setting="": False)
    assert rf.readers_fingerprint(str(vk)) == rf.vrfkit_fingerprint(str(vk))   # without it: vrfkit's alone
