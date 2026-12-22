"""5.147.0: a report to listen to, about two minutes: the text for it, sentence by sentence.

No model runs for this: it's what the report already says, the most important first, in an order that works for the ear:
how it ended, what decided it, up to three things that cost rounds with what to do instead, what went well, one thing to
practise and your focus for the next match. The browser's own voice reads it (static/report_audio.js), so nothing is
sent anywhere."""
from __future__ import annotations

import re

WORDS = 290                 # about two minutes at a normal speed
ISSUES = 3
WPM = 150
VOICE = {"english": "en-US", "german": "de-DE", "deutsch": "de-DE", "french": "fr-FR", "italian": "it-IT", "spanish": "es-ES",
         "portuguese": "pt-PT", "dutch": "nl-NL", "polish": "pl-PL", "turkish": "tr-TR"}
SAY = {
    "en": {"won": "{map}, won {a} to {b}, as {agent}.", "lost": "{map}, lost {a} to {b}, as {agent}.", "draw": "{map}, a draw, as {agent}.",
           "n1": "What cost you the most:", "n2": "The second thing:", "n3": "And the third:", "instead": "Instead:",
           "good": "What went well: {what}, {n} times.", "practise": "This week, practise this:", "focus": "Your focus for the next match: {title}. {do}",
           "round": "round", "against": "against", "to": "to", "meter": "metres", "sec": "seconds"},
    "de": {"won": "{map}, {a} zu {b} gewonnen, als {agent}.", "lost": "{map}, {a} zu {b} verloren, als {agent}.", "draw": "{map}, unentschieden, als {agent}.",
           "n1": "Das hat dich am meisten gekostet:", "n2": "Das Zweite:", "n3": "Und das Dritte:", "instead": "Stattdessen:",
           "good": "Was gut lief: {what}, {n} Mal.", "practise": "Übe diese Woche das:", "focus": "Dein Fokus für das nächste Match: {title}. {do}",
           "round": "Runde", "against": "gegen", "to": "zu", "meter": "Meter", "sec": "Sekunden"},
}


def for_ear(text: str, w: dict) -> str:
    """What reads fine but sounds wrong: R7, 4v2, 13-9, 24 m, 3 s, **bold**, finding ids."""
    t = re.sub(r"[*_`#]+", "", str(text or ""))
    t = re.sub(r"\s*[\[(]?\bF\d+\b(?:, ?F\d+\b)*[\])]?", "", t)
    t = re.sub(r"\bR(\d{1,2})\b", lambda m: f"{w['round']} {m[1]}", t)
    t = re.sub(r"\b([1-5])v([1-5X])\b", lambda m: f"{m[1]} {w['against']} {m[2]}", t)
    t = re.sub(r"\b(\d{1,2})[-–](\d{1,2})\b", lambda m: f"{m[1]} {w['to']} {m[2]}", t)
    t = re.sub(r"\b(\d+(?:\.\d+)?) ?m\b", lambda m: f"{m[1]} {w['meter']}", t)
    t = re.sub(r"\b(\d+(?:\.\d+)?) ?s\b", lambda m: f"{m[1]} {w['sec']}", t)
    return re.sub(r"\s+", " ", t.replace("→", ", ")).strip()


def sentences(text: str) -> list[str]:
    """Split for the voice: one sentence at a time (browsers cut off long texts)."""
    out = [s.strip() for s in re.split(r"(?<=[.!?…])\s+(?=[^a-z])", text) if s.strip()]
    return [s if s[-1] in ".!?…:" else s + "." for s in out]


def _score(meta: dict) -> tuple[int, int] | None:
    n = re.findall(r"\d+", str(meta.get("score") or ""))
    return (int(n[0]), int(n[1])) if len(n) == 2 else None


def _issues(rep: dict) -> list[tuple[str, str, str, str]]:
    """[(title, what happened, instead, practice)], from the checked issues, else from the match review."""
    out = [(i.get("title") or "", i.get("what_happened") or "", i.get("do_instead") or "", i.get("practice") or "")
           for i in (rep.get("coaching") or {}).get("issues") or [] if isinstance(i, dict)]
    if not out:
        rv = rep.get("match_review") or {}
        out = [(i.get("issue") or "", i.get("evidence") or "", i.get("fix") or "", "")
               for i in (rv.get("player_issues") or []) + (rv.get("team_issues") or []) if isinstance(i, dict)]
    return [x for x in out if x[0] or x[1]]


def script(rep: dict, language: str = "English", focus: dict | None = None) -> dict | None:
    """-> {"lang": "de-DE", "parts": [sentence ...], "words", "seconds"}, or None when the report says too little.
    focus: nextfocus.view()["now"]."""
    lang = VOICE.get(str(language or "").strip().lower(), "en-US")
    w = SAY.get(lang[:2], SAY["en"])
    known = lang[:2] in SAY                              # another language: the coach's text without our own words around it
    meta, blocks, end = rep.get("meta") or {}, [], []
    issues = _issues(rep)
    head = (rep.get("coaching") or {}).get("headline") or (rep.get("match_review") or {}).get("headline") or ""
    if not issues and not head:
        return None
    sc = _score(meta)
    if sc and known:
        key = "won" if sc[0] > sc[1] else "lost" if sc[0] < sc[1] else "draw"
        blocks.append(w[key].format(map=meta.get("map") or "?", a=sc[0], b=sc[1], agent=meta.get("agent") or "?"))
    if head:
        blocks.append(for_ear(head, w))
    if known and focus and focus.get("title"):
        from ..i18n import tr
        t = (lambda s: tr(s, "de")) if lang.startswith("de") else (lambda s: s)
        end.append(w["focus"].format(title=t(focus["title"]), do=t(focus.get("do") or "")))
    practice = next((x[3] for x in issues if x[3]), "") or next(
        (d.get("drill") or "" for d in (rep.get("match_review") or {}).get("practice_plan") or [] if isinstance(d, dict)), "")
    if practice:
        end.insert(0, (w["practise"] + " " if known else "") + for_ear(practice, w))
    good = max(rep.get("strengths") or [], key=lambda s: s.get("n") or 0, default=None)
    if good and known and (good.get("n") or 0) >= 2:
        from ..i18n import tr
        lab = str(good.get("label") or "")
        end.insert(0, w["good"].format(what=tr(lab, "de") if lang.startswith("de") else lab, n=good["n"]))
    count = lambda xs: sum(len(x.split()) for x in xs)     # noqa: E731
    for n, (title, what, instead, _p) in enumerate(issues[:ISSUES], 1):
        title = for_ear(title, w).rstrip(".")
        block = [(w[f"n{n}"] + " " if known else "") + title + "."] + ([for_ear(what, w)] if what else [])
        if instead:
            block.append((w["instead"] + " " if known else "") + for_ear(instead, w))
        if n > 1 and count(blocks + block + end) > WORDS:
            break
        blocks += block
    parts = [s for b in blocks + end for s in sentences(b)]
    words = count(parts)
    return {"lang": lang, "parts": parts, "words": words, "seconds": round(60 * words / WPM)}
