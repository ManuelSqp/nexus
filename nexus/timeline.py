"""5.11: one shape for a match, whatever the data came from.

    Timeline -> rounds -> events (kills, plant, defuse) and every player's track

Every position sample says where it came from and how much to trust it:

    source   quality  what
    replay   1.0      the game's replay file: everyone, all round
    kills    1.0      HenrikDev's snapshot of everyone alive at a kill (exact, but only at that moment)
    vod      0.6      read from the minimap in the recording (you always, others when the minimap shows them)

Small adapters fill it (`from_match`, then `add_tracks` with the replay file's or the VOD's paths), and the findings
(analysis/findings.py) only read the timeline. Positions are in game units (100 per metre), times in seconds from the
start of the round."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .analysis.core import buy_type, is_pistol, team_loadout
from .models import Match

QUALITY = {"replay": 1.0, "kills": 1.0, "vod": 0.6}
UNITS_PER_M = 100


@dataclass
class Sample:
    t: float                 # seconds into the round
    x: float
    y: float
    source: str              # replay | kills | vod
    quality: float
    view: float | None = None    # where the player looked (kill snapshots only; analysis/view.py)


@dataclass
class Event:
    t: float
    kind: str                # kill | plant | defuse
    actor: str = ""          # puuid (killer, planter, defuser)
    target: str = ""         # puuid (victim)
    x: float | None = None
    y: float | None = None
    team: str = ""           # the actor's team
    detail: str = ""         # weapon, site
    source: str = "henrik"
    helpers: tuple[str, ...] = ()    # kills: the puuids credited with an assist


@dataclass
class TRound:
    number: int
    winner: str
    attackers: str
    result: str
    events: list[Event] = field(default_factory=list)
    buys: dict[str, str] = field(default_factory=dict)                 # team -> eco | force/half buy | … | pistol
    tracks: dict[str, list[Sample]] = field(default_factory=dict)     # puuid -> samples, sorted by time
    casts: dict[str, list[float]] = field(default_factory=dict)       # 5.32: puuid -> ability cast times (replay file)
    credits: dict[str, int] = field(default_factory=dict)             # 5.33: team -> about its credits (loadout + left)

    def at(self, puuid: str, t: float, max_gap: float = 2.5) -> Sample | None:
        """The sample nearest to `t` (within `max_gap` seconds), or None: the position isn't known then."""
        best = None
        for s in self.tracks.get(puuid) or []:
            d = abs(s.t - t)
            if d <= max_gap and (best is None or d < abs(best.t - t) or (d == abs(best.t - t) and s.quality > best.quality)):
                best = s
        return best

    def deaths(self) -> list[Event]:
        return [e for e in self.events if e.kind == "kill"]

    def snapshot(self, t: float) -> dict[str, Sample]:
        """5.16: everyone's exact position at a kill or plant moment (the snapshot taken then), by puuid. The
        snapshot's own entry wins over the victim's kill position, like the old analysis read it."""
        out: dict[str, Sample] = {}
        for p, samples in self.tracks.items():
            for s in samples:
                if s.source == "kills" and abs(s.t - t) < 1e-6:
                    out.setdefault(p, s)
        return out


@dataclass
class Timeline:
    match_id: str
    map_name: str
    teams: list[str]
    team_of: dict[str, str]                  # puuid -> team
    names: dict[str, str]                    # puuid -> "Name (Agent)"
    rounds: list[TRound]
    sources: list[str] = field(default_factory=list)   # what filled it, e.g. ["henrik", "replay"]

    def to_dict(self) -> dict:
        return asdict(self)


def _add(tracks: dict[str, list[Sample]], puuid: str, s: Sample) -> None:
    tracks.setdefault(puuid, []).append(s)


def from_match(match: Match) -> Timeline:
    """Events and the kill-time snapshots from the match data (HenrikDev)."""
    rounds = []
    for r in match.rounds:
        tr = TRound(number=r.number, winner=r.winning_team, attackers=r.attacking_team, result=r.result,
                    buys={t: buy_type(team_loadout(r, t)[1], is_pistol(match, r)) for t in match.teams},
                    credits={t: sum(s.loadout_value + s.remaining for s in r.stats.values() if s.team == t)
                             for t in match.teams})
        for k in r.kills:
            t = k.t_round_ms / 1000
            tr.events.append(Event(t, "kill", k.killer, k.victim, k.victim_x, k.victim_y, k.killer_team, k.weapon,
                                   helpers=tuple(k.assistants or ())))
            for pl in k.player_locations:
                _add(tr.tracks, pl.puuid, Sample(t, pl.x, pl.y, "kills", QUALITY["kills"], pl.view))
            _add(tr.tracks, k.victim, Sample(t, k.victim_x, k.victim_y, "kills", QUALITY["kills"]))
        for ev in (r.plant, r.defuse):
            if ev is None:
                continue
            t = ev.t_round_ms / 1000
            tr.events.append(Event(t, ev.kind, ev.player, "", ev.x, ev.y, ev.team, ev.site))
            for pl in ev.player_locations:
                _add(tr.tracks, pl.puuid, Sample(t, pl.x, pl.y, "kills", QUALITY["kills"], pl.view))
        tr.events.sort(key=lambda e: e.t)
        rounds.append(tr)
    tl = Timeline(match.match_id, match.map_name, list(match.teams),
                  {p.puuid: p.team for p in match.players.values()},
                  {p.puuid: f"{p.name} ({p.agent})" for p in match.players.values()}, rounds, ["henrik"])
    _sort(tl)
    return tl


def of(match: Match) -> Timeline:
    """5.16: the match's timeline, built once and kept on the match: every analysis reads positions from it."""
    tl = getattr(match, "_timeline", None)
    if tl is None:
        tl = from_match(match)
        try:
            match._timeline = tl
        except AttributeError:
            pass
    return tl


def add_tracks(tl: Timeline, source: str, by_round: dict[int, dict[str, list]]) -> Timeline:
    """Paths from the replay file or the VOD: {round index: {puuid: [(t_s, x, y), …]}}."""
    q = QUALITY.get(source, 0.5)
    used = False
    for idx, paths in (by_round or {}).items():
        if not 0 <= idx < len(tl.rounds):
            continue
        for puuid, pts in (paths or {}).items():
            for p in pts or []:
                try:
                    t, x, y = float(p[0]), float(p[1]), float(p[2])
                except (TypeError, ValueError, IndexError):
                    continue
                _add(tl.rounds[idx].tracks, puuid, Sample(t, x, y, source, q))
                used = True
    if used and source not in tl.sources:
        tl.sources.append(source)
    _sort(tl)
    return tl


def from_analysis(an) -> Timeline:
    """The timeline of a coaching run: the match data, plus the paths the run found (replay file or VOD)."""
    tl = of(an.match)
    source = an.positions or ""
    if source and source not in tl.sources:
        paths: dict[int, dict[str, list]] = {}
        for idx, pts in (an.self_paths or {}).items():
            paths.setdefault(idx, {})[an.focus_puuid] = pts
        for idx, o in (an.vod_others or {}).items():
            for k in ("allies", "players"):
                for puuid, pts in ((o or {}).get(k) or {}).items():
                    paths.setdefault(idx, {})[puuid] = pts
            if 0 <= idx < len(tl.rounds):                # 5.32: everyone's ability casts (replay file)
                for c in (o or {}).get("casts") or []:
                    tl.rounds[idx].casts.setdefault(str(c[1]), []).append(round(c[0] / 1000, 1))
        add_tracks(tl, source, paths)
    return tl


def _sort(tl: Timeline) -> None:
    for r in tl.rounds:
        for puuid in r.tracks:
            r.tracks[puuid].sort(key=lambda s: s.t)


def dist_m(a: Sample | Event, b: Sample | Event) -> float | None:
    if a is None or b is None or a.x is None or b.x is None:
        return None
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5 / UNITS_PER_M
