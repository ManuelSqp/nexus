"""Nexus command line.

  nexus web                             start the web app (profiles, settings, reports)
  nexus history                         list your recent matches
  nexus coach latest --vod match.mp4    full coaching run
  nexus coach <match_id> --no-llm       facts-only report (no Ollama)
  nexus coach <match_id> --replay x.vrf positions of all players from the game's replay file
  nexus sync <match> <vod>              check VOD alignment
  nexus calibrate-minimap <match> <vod> check minimap ROI / calibration
  nexus notes-template <match>          create a notes file to annotate rounds
"""
from __future__ import annotations

import os

import argparse
import sys
import time
from pathlib import Path

from . import pipeline
from .coach.ollama import OllamaError
from .config import Config, load_config
from .henrik import HenrikError
from . import atomic


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _anchor(args) -> pipeline.Anchor | None:
    if getattr(args, "anchor_time", None):
        return pipeline.Anchor(args.anchor_round, args.anchor_kill, args.anchor_time)
    return None


def cmd_vrfkit_update(cfg: Config, args) -> None:
    """4.43: update vrfkit when there's a new version (tested on a kept replay first); see nexus/vrfkit_update.py."""
    import logging

    from . import vrfkit_update as vu
    from .web.store import Store
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    data = Path(args.data).resolve()
    setting = Store(data).get("vrfkit_path") or ""
    if args.rollback:
        try:
            print(f"vrfkit rolled back: {vu.rollback(data, setting)}")
        except vu.UpdateError as e:
            raise SystemExit(str(e))
        return
    st = vu.run(data, setting, force=args.force, dry_run=args.dry_run)
    print(f"vrfkit: {st.get('result')}" + (f" ({st['error']})" if st.get("error") else "")
          + (f" · tested: {st['tested']}" if st.get("tested") and st.get("updated") == st.get("checked") else ""))
    from . import vrpread                              # 5.107: the backup reader too, when it's set up
    if not args.dry_run and vrpread.installed_commit():
        try:
            print(f"ValorantReplayParser: {vrpread.install()}")
        except (vrpread.VrpError, OSError) as e:
            print(f"ValorantReplayParser: {e}")
    if st.get("error"):
        raise SystemExit(1)


def cmd_vrp_install(cfg: Config, args) -> None:
    """5.107: build or update the backup replay reader (ValorantReplayParser); see nexus/vrpread.py."""
    from . import vrpread
    try:
        print(f"ValorantReplayParser: {vrpread.install(force=args.force, say=print)}")
    except vrpread.VrpError as e:
        raise SystemExit(f"ValorantReplayParser: {e}")


def cmd_self_update(cfg: Config, args) -> None:
    """Update Nexus to the newest release (a vX.Y.Z tag); see nexus/self_update.py and deploy/nexus-self-update.*"""
    import logging

    from . import __version__
    from . import self_update as su
    from .web.store import Store
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    data = Path(args.data).resolve()
    repo = Path(__file__).resolve().parent.parent
    st = su.run(repo, data, __version__, store=Store(data), dry_run=args.dry_run)
    print(f"Nexus: {st.get('result')}" + (f" ({st['error']})" if st.get("error") else ""))
    if (data / su.RESTART_FLAG).is_file() and not os.environ.get("INVOCATION_ID"):
        # run by hand, not by nexus-self-update.service (which restarts after a successful update): the running
        # server still has the old version in memory
        print(f"Restart needed: the server still runs the version from before the update. Run\n"
              f"  sudo systemctl restart nexus && sudo systemctl try-restart nexus-worker && rm {data / su.RESTART_FLAG}\n"
              "or next time: Update now on Admin › Server (updates and restarts)")
    if st.get("error"):
        raise SystemExit(1)


def cmd_build_game(cfg: Config, args) -> None:
    """4.48: build the 3D maps and agent models from the game's files in <data>/game (web/gamebuild.py)."""
    from .web.gamebuild import GameBuilder, map_of_files
    data = Path(args.data).resolve()
    b = GameBuilder(data, map_of_files(data))
    if not b.available():
        raise SystemExit(f"No game files in {b.root}: copy the export there first (docs/recordings-and-replays.md › 3D maps from the game's files).")
    t0 = time.time()
    b.build_all(force=args.force, only=args.map or "", say=print, agents=not args.no_agents)
    built = {k: v for k, v in b.status.items() if v != "missing"}
    for k, v in sorted(built.items()):
        print(f"{k}: {v}")
    missing = sorted(k for k, v in b.status.items() if v == "missing")
    if missing:
        print("not in the export: " + ", ".join(missing))
    if not args.no_agents and not args.map:                 # 5.29: whose first-person arms, which idles
        from .stats import fprig
        for line in fprig.summary(b.fp_index()):
            print(line)
    print(f"done in {time.time() - t0:.0f} s")


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------
def cmd_history(cfg: Config, args) -> None:
    for r in pipeline.history(cfg, queue=args.queue, size=args.size):
        print(f"{r['match_id']}  {r['started_at'][:16]:16}  {r['queue']:12} {r['map']:10} "
              f"{r['score']:6} {r['agent']:10} {r['kda']}")


def _load(cfg, ref: str):
    """A match from the command line: a saved .json file, or a match ID / 'latest'."""
    return pipeline.load_match_from_file(ref) if ref.endswith(".json") else pipeline.load_match(cfg, ref)


def cmd_coach(cfg: Config, args) -> None:
    if args.replay:                         # read it once into the replays folder; the run picks it up by match id
        import shutil
        import tempfile
        from . import replayfile
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / Path(args.replay).name
            shutil.copy(args.replay, copy)
            info = replayfile.ingest(copy, pipeline.replays_dir(cfg), cfg.path(cfg.paths.cache_dir) / "vrf_work",
                                     replayfile.vrfkit_path(cfg.replay.vrfkit))
        log(f"· Replay file read: match {info['match_id']}, {info['players']} players, {info['rounds']} rounds")
        if cfg.replay.source != "replay":
            log("! [replay] source is not \"replay\" in the config: the file is kept but not used")
    req = pipeline.CoachRequest(
        match=args.match, match_file=args.match if args.match.endswith(".json") else None, vod=args.vod, mode=args.mode, player=args.player, queue=args.queue,
        no_llm=args.no_llm, no_minimap=args.no_minimap, recalibrate=args.recalibrate,
        anchor=_anchor(args), out_dir=Path(args.out) if args.out else None,
        team_review=args.team,
    )
    res = pipeline.run(cfg, req, log)
    print(res.html)


def cmd_sync(cfg: Config, args) -> None:
    match = _load(cfg, args.match)
    res = pipeline.do_sync(cfg, match, args.vod, _anchor(args), log)
    out = Path(args.vod).with_suffix(".sync.json")
    res.save(out)
    print(out)


def cmd_calibrate(cfg: Config, args) -> None:
    import cv2
    from .video.io import crop, frame_at, open_video, video_info, video_roi
    from .video.minimap import detect_blobs

    match = _load(cfg, args.match)
    puuid = pipeline.focus_player(cfg, match, args.player)
    map_info = pipeline.get_map_info(cfg, match, log)
    info = video_info(args.vod)
    mm = video_roi(cfg.video.minimap_roi, info)
    kf = video_roi(cfg.video.killfeed_roi, info)
    sync = pipeline.do_sync(cfg, match, args.vod, _anchor(args), log)
    cal = None
    if map_info and not args.frames_only:
        _, cal = pipeline.do_minimap(cfg, match, map_info, args.vod, sync, puuid,
                                     recalibrate=True, track=False, log=log)

    out_dir = cfg.path(cfg.paths.output_dir) / "calibration"
    out_dir.mkdir(parents=True, exist_ok=True)
    kills = [k for k in match.kills if k.player_locations][:: max(1, len(match.kills) // 6)][:6]
    team = match.team_of(puuid)
    colors = {"self": (0, 255, 255), "ally": (255, 255, 0), "enemy": (0, 0, 255)}
    with open_video(args.vod) as cap:
        for i, k in enumerate(kills):
            t = sync.vod_time(k.t_match_ms, k.round)
            frame = frame_at(cap, info.fps, t)
            if frame is None:
                continue
            cv2.rectangle(frame, (mm[0], mm[1]), (mm[0] + mm[2], mm[1] + mm[3]), (0, 200, 255), 2)
            cv2.rectangle(frame, (kf[0], kf[1]), (kf[0] + kf[2], kf[1] + kf[3]), (255, 0, 255), 2)
            for b in detect_blobs(crop(frame, mm)):
                cv2.circle(frame, (int(mm[0] + b.px), int(mm[1] + b.py)), 9, colors[b.kind], 2)
            if cal and map_info:
                for pl in k.player_locations:
                    u, v = map_info.to_uv(pl.x, pl.y)
                    px, py = cal.uv_to_px(u, v, match.rounds[k.round].side_of(team))
                    c = (0, 255, 0) if pl.team == team else (0, 0, 255)
                    cv2.drawMarker(frame, (int(mm[0] + px), int(mm[1] + py)), c, cv2.MARKER_CROSS, 14, 2)
            cv2.putText(frame, f"R{k.round + 1} kill @ {t:.1f}s  (circle=detected icon, cross=API position)",
                        (20, info.height - 24), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            p = out_dir / f"calib_{i + 1}.jpg"
            cv2.imwrite(str(p), frame)
            print(p)
    log("Orange box = minimap area, magenta box = kill-feed area. Crosses should sit on the icons.")


def cmd_notes(cfg: Config, args) -> None:
    match = _load(cfg, args.match)
    puuid = pipeline.focus_player(cfg, match, args.player)
    p = pipeline.notes_path(cfg, match.match_id)
    if p.exists() and not args.force:
        raise SystemExit(f"{p} exists (use --force to overwrite)")
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Notes for {match.map_name} {match.started_at[:10]} - write what actually went wrong / right.",
        "# These are shown to the coach for this match AND used as style examples for other matches.",
        "# Leave rounds empty if you have nothing to say about them.",
        f"match_id: {match.match_id}",
        f"player: {match.players[puuid].riot_id}",
        f"map: {match.map_name}",
        "rounds:",
    ]
    for r in pipeline.notes_rounds(match, puuid):
        lines.append(f"  {r['number']}: \"\"   # {r['side']} {'W' if r['won'] else 'L'} at {r['score_before']}"
                     + (f", plant {r['plant']}" if r["plant"] else ""))
    atomic.write_text(p, "\n".join(lines) + "\n")
    print(p)


def cmd_eval(cfg: Config, args) -> None:
    """5.11: score the coach against the labelled matches (Coach › Quality)."""
    from .web import create_app
    from .web.quality import evaluate
    app = create_app(Path(args.data).resolve(), start_workers=False)
    store = app.extensions["nexus"]["store"]
    models = [m.strip() for m in (args.model or "").split(",") if m.strip()]
    if len(models) > 1 and not args.no_llm:                  # 5.31: compare models (Coach › Quality › Compare models)
        from .web.quality import compare, table
        if not store.quality_labels():
            raise SystemExit("No labelled matches yet: label some on their report's job page (Label this match).")
        res = compare(store, models, log=print)
        print("\nmodel                         found  w/ kind   made up  issues   s/match")
        for r in table({k: v for k, v in res.items() if v.get("choice") in models}):
            print(f"{r['name'][:28]:28}  {str(r['found']) + '%':>6}  {str(r['found_kind']) + '%':>7}  "
                  f"{str(r['made_up']) + '%':>8}  {r['issues'] if r['issues'] is not None else '-':>6}  "
                  f"{r['secs'] if r['secs'] is not None else '-':>8}")
        return
    if args.engine == "both" and not args.no_llm:             # the two engines on the same matches and yardstick
        out = {}
        for eng in ("rounds", "findings"):
            print(f"\n== {'round by round' if eng == 'rounds' else 'findings first'}")
            out[eng] = evaluate(store, use_llm=True, model=models[0] if models else "", engine=eng)
        if not out["findings"]["total"]["matches"]:
            raise SystemExit("No labelled matches yet: label some on their report's job page (Label this match).")
        print(f"\n{out['findings']['total']['matches']} labelled matches, {out['findings']['total']['labels']} labelled issues, "
              f"model {out['findings']['model'] or '?'}")
        print("engine             found   unbacked   claims/match   s/match")
        for eng, label in (("rounds", "round by round"), ("findings", "findings first")):
            s, r = out[eng]["total"].get("same") or {}, out[eng]
            print(f"{label:17}  {str(s.get('found_pct')) + '%':>6}  {str(s.get('unbacked_pct')) + '%':>9}  "
                  f"{s.get('claims_per_match') if s.get('claims_per_match') is not None else '-':>13}  "
                  f"{r['secs'] if r['secs'] is not None else '-':>8}")
        print("\nfound: labelled issues a claim names a round of (kind not checked: round by round has none).\n"
              "unbacked: claims with no finding in their rounds, or naming no round.")
        return
    res = evaluate(store, use_llm=not args.no_llm, model=models[0] if models else "",
                   engine="findings" if args.engine == "both" else args.engine)
    t = res["total"]
    if not t["matches"]:
        raise SystemExit("No labelled matches yet: label some on their report's job page (Label this match).")
    def pct(x) -> str:
        return f"{x}%" if x is not None else "-"
    print(f"\n{t['matches']} matches, {t['labels']} labelled issues "
          f"({t['labels_kind']} with a kind, {t['labels_other']} without)")
    print(f"  found by the findings: {t['found_by_findings']} ({pct(t['findings_pct'])})  "
          f"with a kind {t['found_by_findings_kind']}/{t['labels_kind']} ({pct(t['findings_kind_pct'])}), "
          f"without {t['found_by_findings_other']}/{t['labels_other']} ({pct(t['findings_other_pct'])})")
    if res["with_model"]:
        print(f"  found by the coaching: {t['found_by_coaching']} ({pct(t['coaching_pct'])})  "
              f"with a kind {t['found_by_coaching_kind']}/{t['labels_kind']} ({pct(t['coaching_kind_pct'])}), "
              f"without {t['found_by_coaching_other']}/{t['labels_other']} ({pct(t['coaching_other_pct'])})"
              f"  with {res['model']}")
        print(f"  made up (dropped):     {t['made_up']} of {t['claims']} claims"
              + (f" ({t['made_up_pct']}%)" if t["made_up_pct"] is not None else ""))
    print(f"  noise: {t['findings_per_match'] if t['findings_per_match'] is not None else '-'} findings a match"
          + (f", {t['issues_per_report']} issues a report" if t["issues_per_report"] is not None else ""))
    if t["labels_other"] > t["labels_kind"]:
        print("  Most labels have no kind, so 'found' is loose: give labels a kind where one fits.")


def cmd_worker(cfg: Config, args) -> None:
    """5.10: coaching jobs and scheduled work in their own process (the web app with NEXUS_WORKER=external)."""
    from .web.worker import run
    seed = Path(args.config) if Path(args.config).exists() else None
    run(Path(args.data).resolve(), config_seed=seed)


def cmd_web(cfg: Config, args) -> None:
    from .web import create_app, serve
    seed = Path(args.config) if Path(args.config).exists() else None
    app = create_app(Path(args.data).resolve(), config_seed=seed)
    serve(app, args.host, args.port)


# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="nexus", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config.toml")
    from . import __version__
    ap.add_argument("--version", action="version", version=f"Nexus {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    w = sub.add_parser("web", help="start the web app")
    w.add_argument("--host", default="0.0.0.0", help="0.0.0.0 = reachable from your LAN")
    w.add_argument("--port", type=int, default=10070)
    w.add_argument("--data", default="data", help="folder for the database, cache, uploads and reports")

    wk = sub.add_parser("worker", help="run coaching jobs and scheduled work (with NEXUS_WORKER=external on the web app)")
    wk.add_argument("--data", default="data", help="the same data folder as the web app")

    ev = sub.add_parser("eval", help="score the coach against your labelled matches (Coach › Quality)")
    ev.add_argument("--data", default="data", help="the web app's data folder")
    ev.add_argument("--model", help="the model to coach with (default: the one in Settings); several, comma-separated, "
                    "compares them (Coach › Quality › Compare models)")
    ev.add_argument("--no-llm", action="store_true", help="the findings only (seconds, no model)")
    ev.add_argument("--engine", choices=("findings", "rounds", "both"), default="findings",
                    help="which coaching engine to score; both: the two side by side on the same yardstick")

    h = sub.add_parser("history", help="list recent matches")
    h.add_argument("--size", type=int, default=10)
    h.add_argument("--queue", help="competitive | premier | unrated | swiftplay ...")

    def add_anchor(p):
        p.add_argument("--anchor-round", type=int, default=1)
        p.add_argument("--anchor-kill", type=int, default=1)
        p.add_argument("--anchor-time", help="VOD time of that kill, e.g. 03:21.5 (skips auto-sync)")

    c = sub.add_parser("coach", help="analyse + coach a match")
    c.add_argument("match", help="match id, 'latest', or path to a saved v4 match .json")
    c.add_argument("--vod", help="recording of the match (mp4/mkv)")
    c.add_argument("--replay", help="the game's replay file of the match (.vrf), read with vrfkit")
    c.add_argument("--mode", choices=["team", "player", "both"])
    c.add_argument("--player", help="Name#TAG to coach (default: config player)")
    c.add_argument("--queue", help="queue filter when using 'latest'")
    c.add_argument("--no-llm", action="store_true", help="facts-only report, no Ollama")
    c.add_argument("--no-minimap", action="store_true")
    c.add_argument("--team", action="store_true", help="also review every player of your team")
    c.add_argument("--recalibrate", action="store_true", help="ignore cached minimap calibration")
    c.add_argument("--out", help="output directory")
    add_anchor(c)

    s = sub.add_parser("sync", help="align a VOD to the match timeline")
    s.add_argument("match")
    s.add_argument("vod")
    add_anchor(s)

    k = sub.add_parser("calibrate-minimap", help="debug frames for minimap / kill-feed areas")
    k.add_argument("match")
    k.add_argument("vod")
    k.add_argument("--player")
    k.add_argument("--frames-only", action="store_true", help="only draw areas + detections")
    add_anchor(k)

    n = sub.add_parser("notes-template", help="create a notes file for a match")
    n.add_argument("match")
    n.add_argument("--player")
    n.add_argument("--force", action="store_true")

    su = sub.add_parser("self-update", help="update Nexus to the newest release (backup first, goes back on failure)")
    su.add_argument("--data", default="data", help="the data folder of the web app")
    su.add_argument("--dry-run", action="store_true", help="only check whether there's a newer release")
    vp = sub.add_parser("vrp-install", help="build or update the backup replay reader (ValorantReplayParser, needs the .NET 10 SDK)")
    vp.add_argument("--force", action="store_true", help="build again even when it's up to date")
    v = sub.add_parser("vrfkit-update", help="update vrfkit when there's a new version (tested first)")
    v.add_argument("--data", default="data", help="the data folder of the web app")
    v.add_argument("--force", action="store_true", help="build and test even when it's up to date")
    v.add_argument("--dry-run", action="store_true", help="only check whether there's a new version")
    v.add_argument("--rollback", action="store_true", help="go back to the vrfkit before the last update")

    gb = sub.add_parser("build-game", help="build the 3D maps and agent models from the game's files (data/game)")
    gb.add_argument("--data", default="data", help="the data folder of the web app")
    gb.add_argument("--map", help="only this map (e.g. Ascent)")
    gb.add_argument("--force", action="store_true", help="build again even when it's up to date")
    gb.add_argument("--no-agents", action="store_true", help="only the maps")

    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    try:
        {"web": cmd_web, "worker": cmd_worker, "eval": cmd_eval, "history": cmd_history, "coach": cmd_coach, "sync": cmd_sync,
         "calibrate-minimap": cmd_calibrate, "notes-template": cmd_notes,
         "vrfkit-update": cmd_vrfkit_update, "self-update": cmd_self_update, "vrp-install": cmd_vrp_install, "build-game": cmd_build_game}[args.cmd](cfg, args)
    except HenrikError as e:
        raise SystemExit(f"HenrikDev API: {e}")
    except OllamaError as e:
        raise SystemExit(f"Ollama: {e}")
    except ValueError as e:
        raise SystemExit(str(e))


if __name__ == "__main__":
    main()
