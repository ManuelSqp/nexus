"""5.160.2: patches for Ask the coach: what changed on an agent, and what's in a patch.

The local model searched the web eleven times for "when was Astra last changed" and never opened the one page that has it.
So Nexus goes there itself: Riot's wiki lists every change of an agent by patch, newest first, and another page has the date
of every patch. Both are read with coach/webpage.py (public addresses only, kept for six hours)."""
from __future__ import annotations

import re

from ..coach import webpage as wp
from ..coach.tooluse import Tool, ToolError
from ..stats import roles

WIKI = "https://wiki.playvalorant.com/en-us/"
LIST = WIKI + "Patch_Notes"
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
RELEASED = re.compile(rf"\bv?(\d{{1,2}}\.\d{{1,2}})\+?[\s|]{{1,12}}((?:{MONTHS}) \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}})")
ENTRY = re.compile(r"^(?:#{1,6} |- )?(?:Patch )?v(\d{1,2}\.\d{1,2})\b.*$", re.M | re.I)
NEWEST = 8                     # patches shown when no ability was asked for


def _key(name: str) -> str:
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def agent_page(name: str) -> tuple[str, str]:
    """("KAY/O", its wiki address). Raises ToolError for a name that isn't an agent."""
    known = {_key(a): a for a in roles.all_agents()}
    a = known.get(_key(name))
    if a is None:
        raise ToolError(f"{str(name)[:40]!r} isn't an agent. Agents: {', '.join(sorted(known.values()))}")
    return a, WIKI + a.replace("/", "").replace(" ", "_")


def released() -> dict[str, str]:
    """{"13.05": "September 1st, 2026"}; empty when the list can't be read (the changes are still worth something)."""
    try:
        return dict(RELEASED.findall(wp.read_page(LIST)["text"]))
    except wp.PageError:
        return {}


def number(version: str) -> tuple[int, int]:
    a, _, b = version.partition(".")
    return int(a), int(b or 0)


def history(text: str) -> list[tuple[str, str]]:
    """The page's "Update History" as [(patch, its lines)], newest first."""
    head = list(re.finditer(r"^(#{1,6}) Update History\b.*$", text, re.M | re.I))
    if head:                                              # up to the next section
        part = text[head[-1].end():]
        end = re.search(rf"^#{{1,{len(head[-1][1])}}} ", part, re.M)
        part = part[:end.start()] if end else part
    else:
        part = text[max(text.lower().rfind("\nupdate history"), 0):]
    marks = list(ENTRY.finditer(part))
    out = [(m[1], re.sub(r"^#+ |^- ", "", part[m.start():end].strip()))
           for m, end in zip(marks, [*(x.start() for x in marks[1:]), len(part)])]
    return sorted(out, key=lambda x: number(x[0]), reverse=True)


def agent_changes(look, a: dict, size: int = 6000) -> str:
    name, url = agent_page(a["agent"])
    try:
        page = wp.read_page(url)
    except wp.PageError as e:
        raise ToolError(f"{e} Use search_web instead.") from None
    entries = history(page["text"])
    part = "" if entries else wp.found(page["text"], "Update History", size - 300)
    if not entries and not part:
        raise ToolError(f"The page about {name} has no list of changes. Use patch_notes or search_web.")
    n = look.source(url, page["title"])
    look.opened.add(url)
    if not entries:                                       # the wiki looks different now: the passage as it is
        return f"[{n}] {name}'s page on Riot's wiki ({url})\n{part}"
    ability = a.get("ability", "")
    hit = [(v, t) for v, t in entries if _key(ability) in _key(t)] if ability else entries
    head = f"[{n}] Every change to {name} by patch, newest first (Riot's wiki, {url}).\n"
    if not hit:
        head += f"{ability!r} isn't in the list; these are {name}'s newest changes.\n"
        hit = entries
    dates, out, left = released(), [], size - len(head) - 200
    for v, t in hit[:NEWEST if hit is entries else 20]:
        t = f"v{v} ({dates.get(v, 'date unknown')})\n" + "\n".join("  " + x for x in t.split("\n")[1:] or [t])
        if len(t) > left:
            break
        out.append(t)
        left -= len(t) + 1
    rest = [v for v, _ in hit[len(out):]]
    return (head + "\n".join(out) + (f"\nOlder changes: {', '.join(rest[:20])}" if rest else "")
            + "\nTell apart: a change to numbers or how it works (buff, nerf), and a mere bug fix or a new name. If the newest entries are only"
              " fixes or names, give the last real change too, with all its numbers.")


def patch_notes(look, a: dict, size: int = 6000) -> str:
    dates = released()
    v = re.search(r"\d{1,2}\.\d{1,2}", a.get("patch", ""))
    if v is None and not dates:
        raise ToolError("The list of patches can't be read right now. Use search_web instead.")
    v = f"{int(v[0].split('.')[0])}.{v[0].split('.')[1]:0>2}" if v else max(dates, key=number)
    url = f"{LIST}/{v}"
    try:
        page = wp.read_page(url)
    except wp.PageError as e:
        raise ToolError(f"{e} The newest patch is {max(dates, key=number)}." if dates else f"{e} Use search_web instead.") from None
    look.opened.add(url)
    about = a.get("about", "")
    head = f"[{look.source(url, page['title'])}] Patch {v} ({dates.get(v, 'date unknown')}), {url}\n"
    body = wp.found(page["text"], about, size - 300) if about else wp.part(page["text"], 0, size - 300)
    return head + (body or f"{about!r} isn't mentioned in this patch.")


def tools(look) -> list[Tool]:
    s = lambda t: {"type": "string", "description": t}             # noqa: E731
    return [
        Tool("agent_changes", "When and how an agent was changed: every change by patch with its date, newest first. Use this, not a search, for "
             "questions like \"when was Astra last changed\" or \"what did they nerf on Clove\".",
             lambda a, size=6000: agent_changes(look, a, size), {"agent": s("the agent"), "ability": s("only this ability, e.g. Gravity Well; leave out for all")}, ("agent",),
             doing="Looking up the patches", label="Patches", detail=lambda a: ", ".join(x for x in (a["agent"], a.get("ability")) if x), sized=True),
        Tool("patch_notes", "What's in a patch. Without a number: the newest one.",
             lambda a, size=6000: patch_notes(look, a, size), {"patch": s("e.g. 13.05; leave out for the newest"), "about": s("only the parts about this word, e.g. an agent or a map")},
             doing="Looking up the patches", label="Patches", detail=lambda a: ", ".join(x for x in (a.get("patch") or "newest", a.get("about")) if x), sized=True)]
