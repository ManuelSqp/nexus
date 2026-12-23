"""5.160.0: one web page for the coach: its text, what's under which heading, and where a word stands on it.

read_page() only reaches public addresses (websearch._target checks every redirect and connects to exactly the address
it checked) and never runs anything from the page. Pages that need a browser come back empty, and that's said."""
from __future__ import annotations

import re
import time
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlparse

from . import websearch as ws

MAX_BYTES = 4_000_000
CACHE_S = 6 * 3600
CACHE_MAX = 40
_pages: dict[str, tuple[float, dict]] = {}
# opened first when they're among the results, and always allowed
TRUSTED = ("playvalorant.com", "liquipedia.net")
SKIP = {"script", "style", "noscript", "svg", "iframe", "template", "nav", "footer", "head", "button", "select"}
BREAK = {"p", "div", "section", "tr", "table", "ul", "ol", "dl", "dt", "dd", "pre", "blockquote", "header", "figure", "main", "article", "br", "aside"}
LABEL = re.compile(r"(?i)(?:icon )?(?:buff|nerf|bug ?fix|added|removed|changed?|adjust(?:ed|ment)?|rework(?:ed)?|new)(?: icon)?")
HEADING = re.compile(r"^#{1,6} (.+)$", re.M)


class PageError(RuntimeError):
    """Why a page can't be read, in words for the model."""


def host(url: str) -> str:
    h = (urlparse(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def trusted(url: str) -> bool:
    return any(host(url) == t or host(url).endswith("." + t) for t in TRUSTED)


class _Reader(HTMLParser):
    """The page as lines of text: headings as "## …", list items as "- …", table cells with " | " between them."""

    def __init__(self, base: str):
        super().__init__(convert_charrefs=True)
        self.base, self.out, self.links, self.title = base, [], [], ""
        self.skip: list[str] = []
        self.main: list[int | None] = [None, None]
        self._a: tuple[str, int] | None = None
        self._title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title" and not self.title:
            self._title = True
        if tag in SKIP:
            self.skip.append(tag)
        if self.skip:
            return
        if tag == "img":                                   # 5.160.2: "Buff", "Nerf", "Bugfix" are pictures on Riot's wiki
            alt = re.sub(r"\.\w{3,4}$", "", (dict(attrs).get("alt") or "").strip())
            if LABEL.fullmatch(alt):
                self.out.append(f" [{alt}] ")
            return
        if tag in ("main", "article") and self.main[0] is None:
            self.main[0] = len(self.out)
        if re.fullmatch(r"h[1-6]", tag):
            self.out.append("\n" + "#" * int(tag[1]) + " ")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag in ("td", "th"):
            self.out.append(" | ")
        elif tag in BREAK:
            self.out.append("\n")
        elif tag == "a":
            href = dict(attrs).get("href") or ""
            self._a = (href, len(self.out)) if href and not href.startswith("#") else None

    def handle_endtag(self, tag):
        if tag == "title":
            self._title = False
        if tag in self.skip:
            while self.skip.pop() != tag:
                pass
            return
        if self.skip:
            return
        if tag == "a" and self._a:
            href, at = self._a
            text, self._a = " ".join("".join(self.out[at:]).split()), None
            url = urldefrag(urljoin(self.base, href))[0]
            if 1 < len(text) <= 100 and url.startswith(("http://", "https://")):
                self.links.append((text, url))
        elif tag in ("main", "article") and self.main[0] is not None and self.main[1] is None:
            self.main[1] = len(self.out)
        elif tag in BREAK or re.fullmatch(r"h[1-6]", tag):
            self.out.append("\n")

    def handle_data(self, data):
        if self._title:
            self.title += data
        elif not self.skip:
            self.out.append(re.sub(r"\s+", " ", data))


def _lines(parts: list[str]) -> str:
    lines = (" ".join(x.split()).strip(" |") for x in "".join(parts).split("\n"))
    return "\n".join(x for x in lines if x.strip("-#| "))


def parse(html: str, base: str) -> dict:
    """-> {"title", "text", "links": [(words, url)]}"""
    r = _Reader(base)
    r.feed(html)
    r.close()
    text = _lines(r.out[r.main[0]:r.main[1]]) if r.main[0] is not None else ""
    if len(text) < 800:
        text = max(text, _lines(r.out), key=len)
    if len(text) < 200:                                  # e.g. a <nav> that never ends
        raw = ws.html_text(html[:ws.MAX_PAGE_BYTES])
        text = raw if len(raw) > 200 + 2 * len(text) else text
    return {"title": " ".join(r.title.split())[:160], "text": text, "links": r.links}


def read_page(url: str) -> dict:
    """-> {"url", "title", "text", "links"}, kept for six hours. Raises PageError."""
    url = urldefrag(url)[0]
    hit = _pages.get(url)
    if hit and time.time() - hit[0] < CACHE_S:
        return hit[1]
    got = ws.download(url, MAX_BYTES, seconds=20)
    if isinstance(got, str):
        raise PageError(f"{host(url) or 'This page'}: {got}.")
    final, ctype, raw = got
    text = ws.decoded(raw, ctype)
    page = parse(text, final) if "html" in ctype or text.lstrip()[:1] == "<" else {"title": "", "text": text, "links": []}
    if len(page["text"]) < 80:
        raise PageError(f"{host(url)}: the page has no text without a browser.")
    page = {**page, "url": final, "title": page["title"] or host(final)}
    _pages[url] = (time.time(), page)
    for k in list(_pages)[: max(0, len(_pages) - CACHE_MAX)]:
        _pages.pop(k, None)
    return page


# ----------------------------------------------------------------------------- the part the model asked for
def _spots(text: str, words: str) -> list[int]:
    """Where the words stand, headings first; when they never stand together, the lines that have all of them."""
    low, w = text.lower(), " ".join(words.lower().split())
    at = [m.start() for m in re.finditer(re.escape(w), low)]
    if not at:
        each, pos = w.split(), 0
        for line in low.split("\n"):
            if all(x in line for x in each):
                at.append(pos)
            pos += len(line) + 1
    return sorted(at, key=lambda i: not text[text.rfind("\n", 0, i) + 1:].startswith("#"))


def found(text: str, words: str, size: int) -> str:
    """The passages around the words, as many as fit in size."""
    spots = _spots(text, words)
    if not spots:
        return ""
    each = max(400, size // min(len(spots), 5) - 60)
    out, taken, left = [], [], size
    for i in spots:
        if any(a <= i < b for a, b in taken) or left < 300:
            continue
        a = i if text[text.rfind("\n", 0, i) + 1:].startswith("#") else max(0, i - 200)
        a = text.rfind("\n", 0, a) + 1
        b = min(len(text), a + min(each, left - 40))
        taken.append((a, b))
        out.append(f"(from character {a})\n{text[a:b]}")
        left -= b - a + 40
    more = len([i for i in spots if not any(a <= i < b for a, b in taken)])
    return "\n…\n".join(out) + (f"\n({more} more places on this page)" if more else "")


def part(text: str, start: int, size: int) -> str:
    start = max(0, min(start, max(0, len(text) - 1)))
    end = min(len(text), start + size)
    if end < len(text):
        end = max(text.rfind("\n", start + size // 2, end), start + size // 2)
    if start == 0 and end == len(text):
        return text
    return text[start:end] + f"\n(characters {start} to {end} of {len(text)}" + (f"; go on with start={end}" if end < len(text) else "") + ")"


def headings(text: str, limit: int = 25) -> str:
    return ", ".join(f"{m[1][:50]} ({m.start()})" for m in list(HEADING.finditer(text))[:limit])
