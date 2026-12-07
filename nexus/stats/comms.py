"""5.15: comms review: what was said in voice chat, lined up with the rounds.

A recording of the team's voice chat is transcribed on the server (faster-whisper, a local Whisper model: nothing
leaves the server) into timed lines. `align` puts each line into its round using one number from the user: where in
the recording round 1 starts. Per round: what was said, how much, and whether a call came before the first kill.

Recording people needs everyone's consent (in Switzerland Art. 179bis StGB): the upload asks for it every time."""
from __future__ import annotations

import re

QUIET_WORDS = 3          # fewer words than this in a round: a quiet round
MODEL = "small"


def transcribe(path: str, model_size: str = MODEL, language: str | None = None) -> list[dict]:
    """[{start, end, text}] in seconds from the start of the recording. Needs `pip install faster-whisper`."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise RuntimeError("Transcribing needs faster-whisper on the server: pip install -e \".[comms]\"") from e
    model = WhisperModel(model_size, device="auto", compute_type="int8")
    segs, _info = model.transcribe(path, language=language, vad_filter=True)
    return [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segs if s.text.strip()]


def align(segments: list[dict], rounds: list[dict], offset_s: float) -> list[dict]:
    """rounds: [{number, start_s, first_kill_s, end_s, won}] in match time (s from round 1's start).
    offset_s: where round 1 starts in the recording. -> per round: lines, words, quiet, called_first."""
    out = []
    for r in rounds:
        lines = [dict(s, t=round(s["start"] - offset_s - r["start_s"], 1)) for s in segments
                 if r["start_s"] <= s["start"] - offset_s < r["end_s"]]
        words = sum(len(s["text"].split()) for s in lines)
        fk = r.get("first_kill_s")
        out.append({"number": r["number"], "won": r.get("won"), "lines": lines, "words": words,
                    "quiet": words < QUIET_WORDS,
                    "called_first": None if fk is None else any(r["start_s"] + 0 <= s["start"] - offset_s < fk for s in lines)})
    return out


def rounds_of(match, team: str) -> list[dict]:
    """The match's rounds in seconds from round 1's start (from the kills' match times)."""
    starts = [r.start_match_ms for r in match.rounds]
    base = next((s for s in starts if s is not None), 0) or 0
    out = []
    for i, r in enumerate(match.rounds):
        st = ((r.start_match_ms or base) - base) / 1000
        nxt = next((x for x in starts[i + 1:] if x is not None), None)
        end = (nxt - base) / 1000 if nxt is not None else st + 140
        fk = ((r.kills[0].t_match_ms - base) / 1000) if r.kills else None
        out.append({"number": r.number, "start_s": st, "end_s": end, "first_kill_s": fk, "won": r.winning_team == team,
                    "kills_s": [round((k.t_match_ms - base) / 1000, 2) for k in r.kills if k.t_match_ms is not None]})
    return out


# ---------------------------------------------------------------------------- 5.37: where round 1 really starts
SPEECH_AFTER_KILL = 5.0      # s: people call a kill within this
SUGGEST_MIN_KILLS, SUGGEST_MIN_LINES = 8, 15


def suggest_offset(segments: list[dict], rounds: list[dict], guess: float | None = None, span: float = 240.0) -> dict | None:
    """Where round 1 starts in the recording, from the talk: people speak right after kills, so the offset that puts the
    most lines just after the match's kills wins. Searched in 1 s steps within `span` of `guess` (else everywhere).
    -> {"offset", "hits", "kills", "sure"} (sure: it stands out clearly), or None with too little to go on."""
    kills = sorted(k for r in rounds for k in r.get("kills_s") or [])
    starts = sorted(float(s["start"]) for s in segments)
    if len(kills) < SUGGEST_MIN_KILLS or len(starts) < SUGGEST_MIN_LINES:
        return None
    import bisect
    lo = max(0.0, (guess - span) if guess is not None else 0.0)
    hi = (guess + span) if guess is not None else max(0.0, starts[-1] - kills[0])
    scores = []
    off = lo
    while off <= hi:
        n = 0
        for k in kills:                      # a kill with at least one line right after it
            a = bisect.bisect_left(starts, off + k)
            if a < len(starts) and starts[a] <= off + k + SPEECH_AFTER_KILL:
                n += 1
        scores.append((n, off))
        off += 1.0
    if not scores:
        return None
    best_n = max(n for n, _ in scores)
    bests = [o for n, o in scores if n == best_n]          # a plateau as wide as the window: its middle
    best = bests[len(bests) // 2]
    ns = sorted(n for n, _ in scores)
    median = ns[len(ns) // 2]
    one_place = bests[-1] - bests[0] <= 2 * SPEECH_AFTER_KILL
    return {"offset": round(best, 1), "hits": best_n, "kills": len(kills),
            "sure": one_place and best_n >= max(6, 1.4 * median) and best_n >= 0.5 * len(kills)}


def trend(reviews: list[dict]) -> dict:
    """5.37: the team's comms over its reviews (oldest first): per review the numbers, and the last 3 against the ones
    before (words per round, quiet rounds, a call before the first kill)."""
    done = sorted((d for d in reviews if d.get("status") == "done" and d.get("summary")), key=lambda d: d.get("created") or 0)
    rows = [{"id": d["id"], "created": d.get("created") or 0, "map": d.get("map", ""), "words": d["summary"].get("words_per_round"),
             "quiet_pct": round(100 * len(d["summary"].get("quiet") or []) / max(1, d["summary"].get("rounds") or 0)),
             "first_pct": d["summary"].get("called_first_pct")} for d in done]

    def avg(xs, k):
        v = [x[k] for x in xs if x[k] is not None]
        return round(sum(v) / len(v), 1) if v else None
    last, before = rows[-3:], rows[:-3]
    return {"rows": rows, "last": {k: avg(last, k) for k in ("words", "quiet_pct", "first_pct")},
            "before": {k: avg(before, k) for k in ("words", "quiet_pct", "first_pct")} if before else None}


def summary(aligned: list[dict]) -> dict:
    n = len(aligned) or 1
    quiet = [r["number"] for r in aligned if r["quiet"]]
    lost_quiet = [r["number"] for r in aligned if r["quiet"] and r.get("won") is False]
    first = [r for r in aligned if r["called_first"] is not None]
    return {"rounds": len(aligned), "quiet": quiet, "lost_quiet": lost_quiet,
            "words_per_round": round(sum(r["words"] for r in aligned) / n, 1),
            "called_first_pct": round(100 * sum(1 for r in first if r["called_first"]) / len(first)) if first else None}


# ---------------------------------------------------------------------------- 5.45: search the comms
SEARCH_MAX = 200


def _norm(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))


def search(reviews: list[dict], query: str) -> list[dict]:
    """Every line of every finished review with all the words of `query` ("in quotes" = together), newest review
    first: [{id, map, created, round, won, t, text}]. Case and accents don't matter (über = uber)."""
    import re
    q = _norm(query.strip())
    terms = [a or b for a, b in re.findall(r'"([^"]+)"|(\S+)', q)]
    if not terms:
        return []
    out = []
    for d in sorted(reviews, key=lambda d: -(d.get("created") or 0)):
        if d.get("status") != "done":
            continue
        for r in d.get("rounds") or []:
            for line in r.get("lines") or []:
                text = line.get("text") or ""
                if all(t in _norm(text) for t in terms):
                    out.append({"id": d["id"], "map": d.get("map", ""), "created": d.get("created") or 0, "match_id": d.get("match_id", ""),
                                "round": r.get("number"), "won": r.get("won"), "t": line.get("t"), "text": text.strip(),
                                "who": line.get("who") or ""})
                    if len(out) >= SEARCH_MAX:
                        return out
    return out

# ---------------------------------------------------------------- 5.52: the callouts in your comms
GENERIC_MAPS = 3          # a name on this many maps or more is generic (main, site, mid, heaven…)


def callout_names(maps: dict[str, list[str]]) -> dict[str, set[str]]:
    """{map: [region names from valorant-api]} -> {map: {lowercase names}} without "spawn"."""
    return {m: {n.lower() for n in names if n and n.lower() != "spawn"} for m, names in maps.items()}


def _words(text: str) -> str:
    return " " + " ".join(re.findall(r"[a-z0-9]+", _norm(text))) + " "


def callout_use(reviews: list[dict], names: dict[str, set[str]]) -> list[dict]:
    """Per map with a finished review: the callouts said (and how often) and names said that belong to other maps only
    ("hookah" on Ascent). -> [{map, reviews, used: [(name, n)], foreign: [(name, n, [maps])], unused: [names]}]"""
    from collections import Counter
    count = Counter(n for ns in names.values() for n in ns)
    generic = {n for n, k in count.items() if k >= GENERIC_MAPS}
    out = []
    by_map: dict[str, list[dict]] = {}
    for d in reviews:
        if d.get("status") == "done" and d.get("map"):
            by_map.setdefault(d["map"], []).append(d)
    for mp, ds in sorted(by_map.items()):
        own = names.get(mp, set())
        text = "".join(_words(ln.get("text", "")) for d in ds for r in d.get("rounds") or [] for ln in r.get("lines") or [])
        said = lambda n: len(re.findall(rf"(?<= ){re.escape(n)}(?= )", text))   # noqa: E731
        used = Counter({n: said(n) for n in own})
        foreign = []
        for other, ns in names.items():
            if other == mp:
                continue
            for n in ns - own - generic:
                k = said(n)
                if k:
                    foreign.append((n, k, other))
        merged: dict[str, list] = {}
        for n, k, other in foreign:
            merged.setdefault(n, [k, []])[1].append(other)
        out.append({"map": mp, "reviews": len(ds),
                    "used": [(n, k) for n, k in used.most_common() if k],
                    "foreign": sorted(((n, v[0], sorted(v[1])) for n, v in merged.items()), key=lambda x: -x[1]),
                    "unused": sorted(n for n in own - generic if not used[n])})
    return out


# ---------------------------------------------------------------- 5.59: one track per speaker (Craig and the like)
# A Discord recorder like Craig gives a zip with one audio file per person, all starting at the same moment. Each track
# is transcribed on its own, so every line knows who said it: talk share, who makes the first call of a round, and who
# goes quiet when it's tight.
TRACK_AUDIO = (".flac", ".ogg", ".opus", ".mp3", ".wav", ".m4a", ".aac", ".webm")
MAX_TRACKS = 12
MAX_TRACKS_BYTES = 4 * 1024 ** 3
TIGHT_DIFF = 2                 # a round is tight when the score is this close and someone has TIGHT_FROM or more
TIGHT_FROM = 9
QUIET_RATIO = 0.6              # words per tight round under this share of his usual: quiet when it's tight


def speaker_of(filename: str) -> str:
    """"1-adv1ce.flac", "craig-AbC12-2-Mate_0.ogg", "3 Rico#1234.flac" -> "adv1ce", "Mate", "Rico"."""
    import os
    stem = os.path.splitext(os.path.basename(str(filename).replace("\\", "/")))[0]
    parts = [x for x in re.split(r"[-\s]+", stem) if x]
    if parts and parts[0].lower() == "craig":
        parts = parts[2:] if len(parts) > 2 else parts[1:]
    while len(parts) > 1 and parts[0].isdigit():
        parts = parts[1:]
    name = "-".join(parts) if parts else stem
    name = re.sub(r"(#\d{1,4}|_\d{1,3})$", "", name).strip(" _-")
    return name[:40] or "?"


def tracks_from_zip(zip_path, out_dir) -> list[tuple[str, str]]:
    """The audio tracks in a zip, written to out_dir under names of our own (never the zip's paths): [(path, speaker)].
    Folders, other files and more than MAX_TRACKS are left out; ValueError when there's no track or too much."""
    import shutil
    import zipfile
    from pathlib import Path
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out: list[tuple[str, str]] = []
    total = 0
    with zipfile.ZipFile(zip_path) as z:
        members = [m for m in z.infolist() if not m.is_dir()]
        for n, m in enumerate(sorted(members, key=lambda m: m.filename)):
            base = m.filename.replace("\\", "/").rsplit("/", 1)[-1]
            ext = ("." + base.rsplit(".", 1)[-1].lower()) if "." in base else ""
            if base.startswith(".") or ext not in TRACK_AUDIO:
                continue
            if len(out) >= MAX_TRACKS:
                break
            total += m.file_size
            if total > MAX_TRACKS_BYTES:
                raise ValueError("The tracks are too big together (4 GB at most).")
            dest = out_dir / f"track{n:02d}{ext}"
            with z.open(m) as src, open(dest, "wb") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
            out.append((str(dest), speaker_of(base)))
    if not out:
        raise ValueError("No audio tracks in the zip (flac, ogg, opus, mp3, wav, m4a).")
    return out


def merge(tracks: list[tuple[str, list[dict]]]) -> list[dict]:
    """[(speaker, segments)] -> one list of segments with "who", in time order."""
    segs = [dict(s, who=who) for who, ss in tracks for s in ss]
    return sorted(segs, key=lambda s: (s["start"], s.get("who", "")))


def _tight(aligned: list[dict]) -> set[int]:
    """Round numbers that started with a close score late enough to matter (TIGHT_DIFF, TIGHT_FROM)."""
    us = them = 0
    out = set()
    for r in sorted(aligned, key=lambda r: r["number"]):
        if abs(us - them) <= TIGHT_DIFF and max(us, them) >= TIGHT_FROM:
            out.add(r["number"])
        if r.get("won") is True:
            us += 1
        elif r.get("won") is False:
            them += 1
    return out


def speakers(aligned: list[dict]) -> list[dict]:
    """Per speaker (reviews from tracks only): words, talk share, first calls (the first line of a round before its
    first kill), words per round, per tight round, and whether he goes quiet when it's tight.
    [{who, words, share, lines, first_calls, per_round, per_tight, quiet_tight}], the most words first."""
    who_words: dict[str, int] = {}
    who_lines: dict[str, int] = {}
    firsts: dict[str, int] = {}
    tight = _tight(aligned)
    tight_words: dict[str, int] = {}
    for r in aligned:
        lines = [ln for ln in r.get("lines") or [] if ln.get("who")]
        for ln in lines:
            n = len((ln.get("text") or "").split())
            who_words[ln["who"]] = who_words.get(ln["who"], 0) + n
            who_lines[ln["who"]] = who_lines.get(ln["who"], 0) + 1
            if r["number"] in tight:
                tight_words[ln["who"]] = tight_words.get(ln["who"], 0) + n
        calls = [ln for ln in lines if ln.get("t") is not None and ln["t"] >= 0]
        if calls and r.get("called_first"):
            first = min(calls, key=lambda ln: ln["t"])
            firsts[first["who"]] = firsts.get(first["who"], 0) + 1
    total = sum(who_words.values()) or 1
    n_rounds, n_tight = len(aligned) or 1, len(tight)
    out = []
    for who, w in who_words.items():
        per_round = w / n_rounds
        per_other = (w - tight_words.get(who, 0)) / max(1, n_rounds - n_tight)
        per_tight = tight_words.get(who, 0) / n_tight if n_tight else None
        out.append({"who": who, "words": w, "share": round(100 * w / total), "lines": who_lines.get(who, 0),
                    "first_calls": firsts.get(who, 0), "per_round": round(per_round, 1),
                    "per_tight": None if per_tight is None else round(per_tight, 1),
                    "quiet_tight": bool(n_tight >= 2 and per_other >= 3 and per_tight is not None and per_tight < QUIET_RATIO * per_other)})
    for who in {ln.get("who") for r in aligned for ln in r.get("lines") or [] if ln.get("who")} - set(who_words):
        out.append({"who": who, "words": 0, "share": 0, "lines": 0, "first_calls": 0, "per_round": 0.0, "per_tight": None, "quiet_tight": False})
    return sorted(out, key=lambda x: (-x["words"], x["who"].lower()))


# ---------------------------------------------------------------- 5.65: "tag" in voice chat marks a moment
TAG_RE = re.compile(r"\b(tag|mark|markier\w*|clip (?:it|that|das))\b", re.IGNORECASE)


def tagged(review: dict) -> list[dict]:
    """The lines where someone said "tag" (or "mark", "clip that", "markier"): [{round, t, text, who}]."""
    out = []
    for r in review.get("rounds") or []:
        for ln in r.get("lines") or []:
            if TAG_RE.search(ln.get("text") or ""):
                out.append({"round": r.get("number"), "t": ln.get("t"), "text": (ln.get("text") or "").strip(), "who": ln.get("who") or ""})
    return out
