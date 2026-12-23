"""5.154.0: tool calling: the model looks things up before it answers.

converse() gives the model a question and a set of tools. Each turn it either calls tools (their results go back to it)
or answers. Works the same with Ollama and with Claude: both clients have tool_turn(), which takes this module's plain
messages, so a Claude conversation can go on with the local model when the API stops working.

  {"role": "user", "content": str}
  {"role": "assistant", "content": str, "calls": [{"id", "name", "args"}]}
  {"role": "tool", "id", "name", "content": str}

Tools never change anything: they return data, or keep a draft for the player to save (see assist/coachtools.py)."""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Callable

import yaml

log = logging.getLogger(__name__)
MAX_CALLS = 12                 # look-ups per question (5.160.0: 12 instead of 6, so there's room to open pages)
RESULT_CHARS = 6000            # one result; longer ones are cut
PAGE_CHARS = 10000             # a tool that gives its result in parts (a web page)
CHARS_PER_TOKEN = 3.2          # YAML and German: a careful guess
ANSWER_TOKENS = 2500           # kept free for the answer, and for thinking before it (5.160.2: more than 1500)
LAST = ("You can't look up anything more now. Answer the question with what the results above say, and say plainly what you couldn't "
        "find out. Don't announce anything: this is the answer the player reads. ")
DO_IT = "You only said what you're going to do. Do it now: call the tool, or answer the question. "
# "I'll open the patch notes …" with no call behind it (5.160.2)
PLAN = re.compile(r"(?i)^(?:(?:ok(?:ay)?|sure|first|now|gut|zuerst|als erstes)[,.:!]? )?(?:i['’]ll|i will|i['’]m going to|i need to|let me|let['’]s|ich (?:werde|will|muss|schaue|sehe|öffne|suche|"
                  r"prüfe|hole)|lass mich)\b.{0,40}\b(?:open|look|check|search|see|read|find|fetch|pull|verify|öffne|schau|such|prüf|seh|les|nach|hol)")


class ToolsUnsupported(RuntimeError):
    """This model can't call tools."""


class ToolError(RuntimeError):
    """A tool's own message to the model, e.g. "no games on Icebox"."""


@dataclass
class Tool:
    name: str
    about: str
    run: Callable[[dict], object]
    params: dict = field(default_factory=dict)            # name -> JSON schema
    required: tuple = ()
    doing: str = "Looking something up"                   # shown while it runs
    label: str = ""                                       # and under the answer
    detail: Callable[[dict], str] = lambda a: ""
    sized: bool = False                                   # run(args, size): it's told how many characters it may return

    @property
    def schema(self) -> dict:
        return {"type": "object", "properties": self.params, "required": list(self.required)}


def clean_args(raw, schema: dict) -> dict:
    """The model's arguments made to fit the schema: "5" -> 5, "Ascent" -> ["Ascent"], unknown and empty ones dropped."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "{}")
        except ValueError:
            raw = {}
    out = {}
    for k, v in (raw if isinstance(raw, dict) else {}).items():
        s = schema["properties"].get(k)
        if s is None or v is None or v == "" or v == []:
            continue
        t = s.get("type")
        try:
            if t == "integer":
                v = int(float(v))
            elif t == "number":
                v = float(v)
            elif t == "boolean":
                v = v if isinstance(v, bool) else str(v).strip().lower() in ("true", "1", "yes")
            elif t == "array":
                v = v if isinstance(v, list) else [v]
                it = s.get("items") or {}
                if it.get("type") == "string":
                    v = [str(x).strip()[:200] for x in v if isinstance(x, (str, int, float)) and str(x).strip()][:20]
                elif it.get("type") == "object":
                    v = [x for x in v if isinstance(x, dict)][:20]
            elif t == "string":
                v = (" ".join(map(str, v)) if isinstance(v, list) else str(v)).strip()[:2000]
            elif t == "object" and not isinstance(v, dict):
                continue
        except (TypeError, ValueError, OverflowError):
            continue
        if s.get("enum"):
            v = next((e for e in s["enum"] if str(e).lower() == str(v).lower()), None)
            if v is None:
                continue
        out[k] = v
    return out


def calls_in_text(text: str, names: set[str]) -> list[dict]:
    """Some local models write the call as JSON into their answer instead of calling: {"name": …, "arguments": {…}}."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$|</?tool_call>", "", str(text or "").strip()).strip()
    if not t.startswith(("{", "[")):
        return []
    try:
        d = json.loads(t)
    except ValueError:
        return []
    out = []
    for i, x in enumerate(d if isinstance(d, list) else [d]):
        f = x.get("function") if isinstance(x, dict) and isinstance(x.get("function"), dict) else x
        if not isinstance(f, dict) or f.get("name") not in names:
            return []
        out.append({"id": f"text{i}", "name": f["name"], "args": f.get("arguments", f.get("parameters")) or {}})
    return out


def announces(text: str) -> bool:
    """A short text that only says what the model is about to look up."""
    t = text.strip()
    return len(t) < 260 and len(re.findall(r"[.!?](?:\s|$)", t)) <= 2 and not re.search(r"\[\d+\]|\bM\d+", t) and bool(PLAN.match(t))


def as_text(data) -> str:
    return data if isinstance(data, str) else yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=140)


def _cut(text: str, room: int) -> str:
    if len(text) <= room:
        return text
    head = text[:max(0, room - 80)]
    return head[:head.rfind("\n") + 1 or len(head)] + "(cut here: ask for less at once, e.g. fewer games or one map)"


def converse(llm, system: str, user: str, tools: list[Tool], step=lambda doing, detail="": None,
             max_calls: int = MAX_CALLS, typing=None, question: str = "") -> dict:
    """-> {"text": the answer, "used": [{"name", "label", "detail"}]}. Raises ToolsUnsupported before anything was looked up
    when the model can't use tools. question: said again when the look-ups are used up. typing(text so far): called while the answer is being written ("" = not the answer after all)."""
    show = typing and (lambda t: typing("" if t.lstrip().startswith(("{", "[{", "```", "<tool")) else t))        # a call written as text isn't shown
    by = {t.name: t for t in tools}
    msgs: list[dict] = [{"role": "user", "content": user}]
    used: list[dict] = []
    seen: set[str] = set()
    fixed = len(system) + len(user) + sum(len(json.dumps(t.schema)) + len(t.about) for t in tools)

    def room() -> int:
        """Characters left for results. Asked every turn: the local model that takes over from Claude has less."""
        window = int(getattr(llm, "context_tokens", 0) or 16384)
        return int((window - ANSWER_TOKENS) * CHARS_PER_TOKEN) - fixed - sum(len(m["content"]) + 60 for m in msgs[1:])
    calls_left, pushed, again = max_calls, 0, f"The question: {question}" if question else ""
    while True:
        for m in msgs:                                    # too long for this model: the oldest results shrink first
            if room() >= 0:
                break
            if m["role"] == "tool":
                m["content"] = _cut(m["content"], 400)
        may = calls_left > 0 and room() > 1200
        if not may and len(msgs) > 1 and msgs[-1]["role"] != "user":
            # 5.160.2: say so. The tools used to disappear without a word, and the "answer" was the next thing it wanted to look up
            msgs.append({"role": "user", "content": LAST + again})
        out = llm.tool_turn(system, msgs, tools, allow=may, **({"typing": show} if show else {}))
        text, calls = out["text"], out["calls"]
        if may and not calls:
            calls = calls_in_text(text, set(by))
            text = "" if calls else text
        if not may or not calls:
            if announces(text):
                if show:
                    show("")
                if pushed < 2:
                    pushed += 1
                    msgs += [{"role": "assistant", "content": text, "calls": []}, {"role": "user", "content": (DO_IT if may else LAST) + again}]
                    continue
                text = ""                                 # never shown as an answer
            if text or not may or pushed >= 2:
                return {"text": text, "used": used}
            calls_left = 0                                # neither a call nor an answer: ask once more, without tools
            continue
        if show:
            show("")                                      # "Let me look at …": the look-ups come first
        calls = calls[:4]
        msgs.append({"role": "assistant", "content": text, "calls": calls})
        for c in calls:
            t = by.get(c["name"])
            if t is None:
                res = f"There is no tool {str(c['name'])[:40]!r}. Tools: {', '.join(by)}"
            else:
                args = clean_args(c["args"], t.schema)
                key = c["name"] + json.dumps(args, sort_keys=True)
                missing = [r for r in t.required if r not in args]
                if missing:
                    res = "Missing: " + ", ".join(missing)
                elif key in seen:
                    res = "You already have this result above. Use it, or look up something else."
                elif calls_left <= 0:
                    res = "No look-ups left: answer with what you have."
                else:
                    seen.add(key)
                    detail, size = "", max(1200, min(PAGE_CHARS, room() // 3))      # a third of what's left: the next pages fit too
                    try:
                        detail = t.detail(args)[:120]
                        step(t.doing, detail)
                        res = as_text(t.run(args, size) if t.sized else t.run(args))
                        used.append({"name": t.name, "label": t.label or t.name, "detail": detail})
                    except ToolError as e:
                        res = str(e)
                    except Exception:                     # noqa: BLE001 (one broken look-up never breaks the answer)
                        log.exception("coach tool %s", t.name)
                        res = "This look-up failed. Go on without it and don't guess its result."
            calls_left -= 1
            res = _cut(res, max(300, min(PAGE_CHARS + 2000 if t and t.sized else RESULT_CHARS, room() - 100)))
            msgs.append({"role": "tool", "id": c["id"], "name": c["name"], "content": res})
