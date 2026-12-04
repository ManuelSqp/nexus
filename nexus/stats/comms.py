"""5.15: comms review: what was said in voice chat, lined up with the rounds.

A recording of the team's voice chat is transcribed on the server (faster-whisper, a local Whisper model: nothing
leaves the server) into timed lines. `align` puts each line into its round using one number from the user: where in
the recording round 1 starts. Per round: what was said, how much, and whether a call came before the first kill.

Recording people needs everyone's consent (in Switzerland Art. 179bis StGB): the upload asks for it every time."""
from __future__ import annotations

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
        out.append({"number": r.number, "start_s": st, "end_s": end, "first_kill_s": fk, "won": r.winning_team == team})
    return out


def summary(aligned: list[dict]) -> dict:
    n = len(aligned) or 1
    quiet = [r["number"] for r in aligned if r["quiet"]]
    lost_quiet = [r["number"] for r in aligned if r["quiet"] and r.get("won") is False]
    first = [r for r in aligned if r["called_first"] is not None]
    return {"rounds": len(aligned), "quiet": quiet, "lost_quiet": lost_quiet,
            "words_per_round": round(sum(r["words"] for r in aligned) / n, 1),
            "called_first_pct": round(100 * sum(1 for r in first if r["called_first"]) / len(first)) if first else None}
