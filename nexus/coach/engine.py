"""Coaching pipeline: analysis -> (optional VOD tracking) -> LLM round + match review."""
from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from .. import __version__
from ..analysis.player import PlayerRoundFacts, analyse_player_round, player_match_stats
from ..analysis.team import TeamRoundFacts, analyse_team_round, team_match_stats
from ..analysis.view import ViewModel, calibrate
from ..maps import MapInfo
from ..models import Match
from ..pipeline import note_rounds
from . import prompts
from .ollama import Ollama
from .replay import build_replay
from .summarize import match_stats_block, round_summary
from .. import atomic


@dataclass
class Analysis:
    match: Match
    focus_puuid: str
    team: str
    map_info: MapInfo | None
    team_facts: list[TeamRoundFacts]
    player_facts: list[PlayerRoundFacts]
    team_stats: object
    player_stats: object
    minimap: dict[int, dict] = field(default_factory=dict)   # round index -> describe_track()
    view: ViewModel = field(default_factory=ViewModel)
    self_paths: dict[int, list] = field(default_factory=dict)  # round index -> [(t_s, x, y)] from the VOD
    vod_others: dict[int, dict] = field(default_factory=dict)  # round index -> {"allies": {puuid: path}, "enemies": [...]}
    # (from a replay file also "players": {enemy puuid: path}; enemies are then known all round, not only when seen)
    nav: object | None = None                                   # NavGrid for estimated routes
    positions: str = ""                                         # where minimap/self_paths came from: "replay", "vod" or ""


def analyse(match: Match, focus_puuid: str, map_info: MapInfo | None) -> Analysis:
    team = match.team_of(focus_puuid)
    vm = calibrate(match)
    tf = [analyse_team_round(match, r, team, map_info, vm) for r in match.rounds]
    pf = [analyse_player_round(match, r, focus_puuid, map_info, vm) for r in match.rounds]
    return Analysis(
        match=match, focus_puuid=focus_puuid, team=team, map_info=map_info,
        team_facts=tf, player_facts=pf,
        team_stats=team_match_stats(match, team, tf),
        player_stats=player_match_stats(match, focus_puuid, pf, vm),
        view=vm,
    )


# ---------------------------------------------------------------------------
# knowledge: playbook + user's own notes
# ---------------------------------------------------------------------------
PLAYBOOK_TITLE = "Team playbook (judge decisions against this)"
OWN_TITLE = "The player's own playbook (on top of the team's; where they differ, this one is newer)"


def load_playbook(path: Path, map_name: str, title: str = PLAYBOOK_TITLE) -> str:
    if not path.is_file():
        return ""
    pb = yaml.safe_load(path.read_text()) or {}
    if not isinstance(pb, dict):
        return f"\n{title}:\n" + str(pb) + "\n"
    maps = pb.get("maps")
    if not isinstance(maps, dict):
        maps = {}
    relevant = {k: v for k, v in pb.items() if k != "maps"}
    for name, data in maps.items():
        if str(name).lower() == map_name.lower():
            relevant["this_map"] = {name: data}
    if not relevant:
        return ""
    return f"\n{title}:\n" + yaml.safe_dump(relevant, sort_keys=False, allow_unicode=True)


def _text(p: Path | None) -> str:
    try:
        return p.read_text().strip() if p and p.is_file() else ""
    except OSError:
        return ""


def playbook_note(own: Path | None, team: Path | None) -> str:
    """5.30: which playbooks the coach gets, for the job's log."""
    t, o = _text(team), _text(own)
    if t:
        return "the team's, with the player's own on top" if o and o != t else "the team's"
    return "the player's own" if o else ""


def rules_block(path: Path | None) -> str:
    """5.150.0: the rulebook's rules marked for the coach ("" without any). path: the team's rules.json (stats/teamrules.py)."""
    try:
        rules = json.loads(Path(path).read_text()) if path else []
    except (OSError, ValueError):
        return ""
    lines = [r["text"] for r in rules if isinstance(r, dict) and r.get("in") and r.get("coach") and r.get("text")][:20]
    return ("\nTeam rules (agreed by the whole team; say it when a round clearly breaks one, and which one):\n"
            + "\n".join(f"- {x}" for x in lines) + "\n") if lines else ""


def load_playbooks(own: Path | None, team: Path | None, map_name: str) -> str:
    """5.30: the team's playbook, then the player's own on top of it (left out when it's the same text, e.g. a copy
    of the team's). Without a team playbook the player's own is the team playbook, as before."""
    rules = rules_block(team.with_name("rules.json")) if team else ""      # 5.150.0: the rulebook's rules for the coach
    t, o = _text(team), _text(own)
    if not t:
        return (load_playbook(own, map_name) if own else "") + rules
    out = load_playbook(team, map_name)
    if o and o != t:
        out += load_playbook(own, map_name, OWN_TITLE)
    return out + rules


PLAYBOOK_RULE = ("\nWhere the playbook covers it, advise within it (its defaults, executes, setups, economy) and "
                 "say when the facts show it wasn't followed; don't contradict it without saying why.\n")


def playbook_for(cfg, map_name: str = "", hint: str = "") -> str:
    """5.33: the player's playbooks (the team's, his own on top) for any prompt. Without a map, the map named in
    `hint` (a question) picks the map section; with neither, only what's outside `maps`. "" without a playbook."""
    coach = getattr(cfg, "coach", None)
    if coach is None:
        return ""
    own = Path(cfg.path(coach.playbook)) if getattr(coach, "playbook", "") else None
    team = Path(cfg.path(coach.team_playbook)) if getattr(coach, "team_playbook", "") else None
    if not map_name and hint:
        names = set()
        for p in (team, own):
            try:
                doc = yaml.safe_load(p.read_text()) if p and p.is_file() else None
            except (OSError, yaml.YAMLError):
                doc = None
            if isinstance(doc, dict) and isinstance(doc.get("maps"), dict):
                names |= {str(k) for k in doc["maps"]}
        map_name = next((n for n in sorted(names) if n.lower() in hint.lower()), "")
    try:
        text = load_playbooks(own, team, map_name or "\0")
    except (OSError, yaml.YAMLError):
        return ""
    return text + PLAYBOOK_RULE if text else ""


def load_notes(notes_dir: Path, match_id: str) -> tuple[dict[int, str], list[str]]:
    """Returns (notes for this match by round number, example notes from other matches)."""
    this: dict[int, str] = {}
    examples: list[str] = []
    if not notes_dir.exists():
        return this, examples
    for p in sorted(notes_dir.glob("*.y*ml")):
        try:
            d = yaml.safe_load(p.read_text()) or {}
        except yaml.YAMLError:
            continue
        rounds = note_rounds(d)
        if isinstance(d, dict) and d.get("match_id") == match_id:
            this = rounds
        else:
            examples.extend(rounds.values())
    return this, examples[:10]


# 5.27: why a line was marked 👎 (web/coachratings.py), as the coach is told it
WHY_PROMPT = {"made_up": "it didn't happen", "wrong_round": "wrong round or player", "not_useful": "true but not useful",
              "vague": "too vague", "wrong_advice": "bad advice"}


def load_votes(notes_dir: Path, match_id: str = "") -> tuple[list[str], list[str]]:
    """Lines from earlier reports the user marked 👍 (liked) and 👎 (disliked), newest first.
    The file sits next to the notes folder (profiles/<id>/feedback_votes.json)."""
    f = Path(notes_dir).parent / "feedback_votes.json"
    try:
        votes = json.loads(f.read_text()).get("votes", [])
    except (OSError, ValueError):
        return [], []
    votes = [v for v in votes if isinstance(v, dict) and v.get("text") and v.get("match_id") != match_id]
    liked = [v["text"] for v in reversed(votes) if v.get("vote") == "up"]
    disliked = [v["text"] + (f" (why: {WHY_PROMPT[v['why']]})" if v.get("why") in WHY_PROMPT else "")   # 5.27
                for v in reversed(votes) if v.get("vote") == "down"]
    return list(dict.fromkeys(liked))[:6], list(dict.fromkeys(disliked))[:5]


def _examples_block(examples: list[str], liked: list[str] | None = None, disliked: list[str] | None = None) -> str:
    out = ""
    if examples:
        out += ("\nExamples of round feedback the user wrote themselves. Match this level of detail, "
                "directness and what they care about:\n" + "\n".join(f"- {e}" for e in examples) + "\n")
    if liked:
        out += ("\nFeedback from earlier reports the user marked as helpful (write like this):\n" +
                "\n".join(f"- {e}" for e in liked) + "\n")
    if disliked:
        out += ("\nFeedback from earlier reports the user marked as NOT helpful (don't write like this):\n" +
                "\n".join(f"- {e}" for e in disliked) + "\n")
    return out


# ---------------------------------------------------------------------------
# LLM
# ---------------------------------------------------------------------------
@dataclass
class CoachReport:
    meta: dict
    team_stats: dict
    player_stats: dict
    rounds: list[dict]          # per round: facts + llm feedback + vod times
    match_review: dict
    sync: dict | None = None
    map: dict | None = None
    agents: dict | None = None
    team_review: dict | None = None   # whole-team review (coach/teamreview.py)
    findings: list | None = None      # 5.11: what code found cost rounds (analysis/findings.py), F1, F2, …
    coaching: dict | None = None      # 5.11: "Findings first": the model's issues, each checked against the findings
    progress: dict | None = None      # the last report's issues measured again in this match (findings.progress)
    strengths: list | None = None     # what went well, found by code (analysis/strengths.py)
    utility: dict | None = None       # 5.44: every ability use of our team per round (replay file; utility_table)
    power: dict | None = None         # the power graph per round (stats/power.py, filled by pipeline.py)
    skills: dict | None = None        # skills graded against your rank's lobbies (stats/skills.py, pipeline.py)

    def save(self, path: Path) -> None:
        atomic.write_json(path, asdict(self), indent=2, default=str)


PLACEHOLDERS = {"", "n/a", "na", "none", "-", "nothing", "null"}
STOP_AFTER_FAILS = 3        # rounds failed in a row (or `parallel`, if higher): the model is down, stop waiting for it
GAVE_UP = "Skipped: the model stopped answering"


def _is_filler(text) -> bool:
    """'N/A', 'None.' or 'None. The round went fine' - nothing to act on."""
    first = str(text or "").strip().split(".")[0].split(" - ")[0].strip().lower()
    return first in PLACEHOLDERS


def clean_feedback(fb: dict) -> dict:
    """Drop filler the model writes into required fields ('N/A', '-'), so the report hides them."""
    for side in ("team", "player"):
        part = fb.get(side)
        if isinstance(part, dict) and _is_filler(part.get("better_option")):
            part.pop("better_option", None)
    if _is_filler(fb.get("check_in_vod")):
        fb.pop("check_in_vod", None)
    return fb


def findings_of(an: Analysis, mode: str, rules: dict | None = None) -> list[dict]:
    """5.11: the findings for this report: the team's (team / both), or the player's own and the team-wide ones.
    rules (5.33): the playbooks' economy_rules (playbook_rules)."""
    from .. import timeline
    from ..analysis import findings as fnd
    tl = timeline.from_analysis(an)
    return fnd.as_dicts(fnd.find(tl, an.team, an.map_info, focus=an.focus_puuid if mode == "player" else None,
                                 rules=rules))


def strengths_of(an: Analysis, mode: str) -> list[dict]:
    """What went well, by kind (analysis/strengths.py): the team's, or for "player" the player's own and the team's."""
    from .. import timeline
    from ..analysis import strengths as st
    tl = timeline.from_analysis(an)
    return st.summary(st.find(tl, an.team, focus=an.focus_puuid if mode == "player" else None))


def playbook_rules(own: Path | None, team: Path | None) -> dict:
    """5.33: the economy_rules of the team's playbook, the player's own on top."""
    from ..analysis import findings as fnd
    docs = []
    for p in (team, own):
        try:
            docs.append(yaml.safe_load(p.read_text()) if p and Path(p).is_file() else None)
        except (OSError, yaml.YAMLError):
            docs.append(None)
    return fnd.rules_of(*docs)


def run_coach(an: Analysis, llm: Ollama | None, mode: str = "both", language: str = "English",
              playbook_path: Path | None = None, notes_dir: Path | None = None,
              parallel: int = 4, sync=None, progress=None, engine: str = "rounds",
              team_playbook_path: Path | None = None) -> CoachReport:
    m = an.match
    found = findings_of(an, mode, playbook_rules(playbook_path, team_playbook_path))
    if notes_dir is not None:                      # 5.32: the same thing in earlier matches on this map
        from ..analysis import findings as fnd
        found = fnd.with_history(Path(notes_dir) / "findings_history.json", m.match_id, m.map_name, found,
                                 rounds=len(m.rounds))
    if sync is not None:                           # where each finding is in the recording ("Watch" in the report)
        for f in found:
            r = m.rounds[f["round"] - 1] if 0 < f["round"] <= len(m.rounds) else None
            if r is not None and r.start_match_ms is not None:
                f["vod"] = round(sync.vod_time(r.start_match_ms + int(f["t"] * 1000), r.index), 2)
    me = m.players[an.focus_puuid]
    score = f"{m.team_rounds_won.get(an.team, 0)}-{m.team_rounds_won.get(m.other_team(an.team), 0)}"
    team_label = f"team {an.team} on {m.map_name}"
    who = prompts.who(mode, f"{me.riot_id} ({me.agent})", team_label)
    playbook = load_playbooks(playbook_path, team_playbook_path, m.map_name)      # 5.30: the team's, then his own
    own_notes, examples = load_notes(notes_dir, m.match_id) if notes_dir else ({}, [])
    liked, disliked = load_votes(notes_dir, m.match_id) if notes_dir else ([], [])

    callouts = sorted({c.label for c in an.map_info.callouts}) if an.map_info else None
    has_vod = sync is not None
    schema = prompts.round_schema(mode, callouts, has_vod)
    round_sys = prompts.ROUND_SYSTEM.format(
        who=who, language=language, playbook=playbook, examples=_examples_block(examples, liked, disliked),
        evidence_rule=prompts.EVIDENCE_WITH_VOD if has_vod else prompts.EVIDENCE_NO_VOD,
        fields=prompts.field_guide(schema))

    inputs = []
    for i, r in enumerate(m.rounds):
        tf = an.team_facts[i] if mode in ("team", "both") else None
        pf = an.player_facts[i] if mode in ("player", "both") else None
        inputs.append(round_summary(tf, pf, an.minimap.get(r.index), own_notes.get(r.number)))

    stop_after = max(STOP_AFTER_FAILS, parallel)
    fails_in_a_row = 0
    lock = threading.Lock()

    def _one(i: int) -> dict:
        nonlocal fails_in_a_row
        if llm is None:
            return {}
        with lock:
            if fails_in_a_row >= stop_after:
                return {"error": GAVE_UP}
        try:
            fb = clean_feedback(llm.chat_json(round_sys, inputs[i], schema))
        except Exception as e:  # keep the report usable if one round fails
            with lock:
                fails_in_a_row += 1
            return {"error": str(e)}
        with lock:
            fails_in_a_row = 0
        return fb

    feedback: list[dict] = [{}] * len(inputs)
    coaching = None
    if engine == "findings":                      # 5.11: one call, every claim checked against the findings
        if llm is not None:
            from .findings_coach import coach as findings_coach
            coaching = findings_coach(llm, found, who, language, score, playbook,
                                      examples=_examples_block([], liked, disliked))
            if progress:
                progress(len(inputs), len(inputs))
        llm_rounds = None
    else:
        llm_rounds = llm
    if llm_rounds is not None:
        with ThreadPoolExecutor(max_workers=max(1, parallel)) as ex:
            for n, (i, fb) in enumerate(zip(range(len(inputs)), ex.map(_one, range(len(inputs))))):
                feedback[i] = fb
                if progress:
                    progress(n + 1, len(inputs))

    # ---- match review -------------------------------------------------
    match_review: dict = {}
    gave_up = fails_in_a_row >= stop_after or (llm_rounds is not None and all("error" in fb for fb in feedback))
    if gave_up:
        match_review = {"error": GAVE_UP}
    elif llm_rounds is not None:
        stats_txt = match_stats_block(an.team_stats if mode != "player" else None,
                                      an.player_stats if mode != "team" else None)
        digest = []
        for i, fb in enumerate(feedback):
            if not fb or "error" in fb:
                continue
            line = {"round": i + 1, "importance": fb.get("importance"), "summary": fb.get("summary")}
            if "team" in fb:
                line["team_mistakes"] = fb["team"].get("mistakes")
            if "player" in fb:
                line["player_mistakes"] = fb["player"].get("mistakes")
            digest.append(line)
        user = ("MATCH STATS\n" + stats_txt + "\nROUND REVIEWS\n" +
                yaml.safe_dump(digest, sort_keys=False, allow_unicode=True, width=120))
        mschema = prompts.match_schema(mode)
        try:
            match_review = llm.chat_json(
                prompts.MATCH_SYSTEM.format(who=who, language=language, playbook=playbook,
                                            fields=prompts.field_guide(mschema)),
                user, mschema)
        except Exception as e:
            match_review = {"error": str(e)}
        # "Complete" starts with "What cost rounds" too: one more call, every issue checked against the findings
        if found:
            from .findings_coach import coach as findings_coach
            coaching = findings_coach(llm, found, who, language, score, playbook,
                                      examples=_examples_block([], liked, disliked))

    # ---- assemble -----------------------------------------------------
    rounds_out = []
    for i, r in enumerate(m.rounds):
        vod = None
        if sync is not None and r.start_match_ms is not None:
            vod = {
                "start": round(sync.vod_time(r.start_match_ms, r.index), 2),
                "kills": [round(sync.vod_time(k.t_match_ms, r.index), 2) for k in r.kills],
            }
            my_death = next((k for k in r.kills if k.victim == an.focus_puuid), None)
            if my_death:
                vod["your_death"] = round(sync.vod_time(my_death.t_match_ms, r.index), 2)
            if r.kills:
                vod["first_kill"] = vod["kills"][0]
            mine = [round(sync.vod_time(k.t_match_ms, r.index), 2) for k in r.kills if k.killer == an.focus_puuid]
            if mine:                                   # 5.00: the player's own kills (highlights are cut from them)
                vod["your_kills"] = mine
        rounds_out.append({
            "number": r.number,
            "team_facts": asdict(an.team_facts[i]),
            "player_facts": asdict(an.player_facts[i]),
            "minimap": an.minimap.get(r.index),
            "own_note": own_notes.get(r.number),
            # teammates who were AFK or never left spawn this round (Riot's own flags)
            "afk": [{"name": m.players[st.puuid].name if st.puuid in m.players else "?", "spawn": not st.was_afk}
                    for st in r.stats.values() if st.team == an.team and (st.was_afk or st.stayed_in_spawn)],
            "llm_input": inputs[i],
            "feedback": feedback[i],
            "vod": vod,
            "replay": build_replay(m, r, an.focus_puuid, an.map_info, an.view, an.self_paths.get(r.index), an.nav,
                                   an.vod_others.get(r.index)),
        })

    prog = None
    if notes_dir is not None:                      # what this report puts first, and how the last report's focus went
        from ..analysis import findings as fnd
        hist_path = Path(notes_dir) / "findings_history.json"
        fnd.remember_focus(hist_path, m.match_id, fnd.focus_kinds(found, coaching))
        prog = fnd.progress(hist_path, m.match_id)
    meta = {
        "match_id": m.match_id, "map": m.map_name, "queue": m.queue, "started_at": m.started_at,
        "player": me.riot_id, "agent": me.agent, "team": an.team,
        "score": score,
        "mode": mode, "model": llm.model if llm else None, "valcoach_version": __version__,
        "engine": engine,
        "positions": an.positions or None,          # "replay" (replay file), "vod" (VOD minimap) or None
        "llm_failed_rounds": [r.number for r, fb in zip(m.rounds, feedback) if "error" in fb], "llm_gave_up": gave_up,
        "roster": [{"name": p.riot_id, "agent": p.agent, "team": p.team,
                    "k": p.kills, "d": p.deaths, "a": p.assists,
                    "acs": round(p.score / max(1, len(m.rounds)), 1)} for p in m.players.values()],
    }
    return CoachReport(
        meta=meta,
        team_stats=asdict(an.team_stats),
        player_stats=asdict(an.player_stats),
        rounds=rounds_out,
        match_review=match_review,
        sync=asdict(sync) if sync is not None else None,
        findings=found,
        coaching=coaching,
        progress=prog,
        strengths=strengths_of(an, mode),
        utility=utility_table(an),
    )


def utility_table(an) -> dict | None:
    """5.44: our team's ability use per round, from the replay file's casts (None without them): per player the
    abilities a round, rounds with none, the share used before the round's first fight and the deaths with none used.
    -> {"rounds": [n], "won": [bool], "players": [{name, agent, per: [[uses, before first fight, died with none] |
    None], total, avg, none, pre_pct, dry_deaths}]}"""
    from .. import timeline
    try:
        tl = timeline.from_analysis(an)
    except Exception:                                  # noqa: BLE001 (no timeline: no table)
        return None
    if not any(r.casts for r in tl.rounds):
        return None
    team = an.team
    out = []
    for p in sorted((p for p in an.match.players.values() if p.team == team), key=lambda p: p.name.lower()):
        per = []
        for r in tl.rounds:
            if not r.casts:
                per.append(None)
                continue
            ts = r.casts.get(p.puuid) or []
            deaths = r.deaths()
            first = deaths[0].t if deaths else None
            died = next((e.t for e in deaths if e.target == p.puuid), None)
            per.append([len(ts), sum(1 for t in ts if first is None or t <= first),
                        died is not None and not any(t <= died for t in ts)])
        known = [x for x in per if x is not None]
        total = sum(x[0] for x in known)
        out.append({"name": p.name, "agent": p.agent, "per": per, "total": total,
                    "avg": round(total / len(known), 1) if known else 0, "none": sum(1 for x in known if not x[0]),
                    "pre_pct": round(100 * sum(x[1] for x in known) / total) if total else 0,
                    "dry_deaths": sum(1 for x in known if x[2]), "rounds": len(known)})
    return {"rounds": [r.number for r in tl.rounds], "won": [r.winner == team for r in tl.rounds], "players": out}
