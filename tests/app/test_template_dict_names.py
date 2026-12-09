"""Jinja trap: on a dict, `x.update`, `x.items`, `x.keys`... give the dict's built-in method, not the value under that
key (Admin › Overview showed "not set up" for months because of `r.update`). Templates use x['update'] for these.
This scans every template's Jinja expressions (not <script> blocks, where `.items` on a JSON object is fine)."""
import re
from pathlib import Path

NAMES = ("update", "items", "keys", "values", "get_", "pop", "copy", "clear", "setdefault", "popitem", "fromkeys")
TEMPLATES = Path(__file__).resolve().parents[2] / "nexus" / "web" / "templates"
EXPR = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.S)
# x.items.y / x.update.y / x.items| ... : a dict method used as if it were a value (a call x.items() is fine)
BAD = re.compile(r"\b[a-z_][a-z0-9_]*\.(%s)\b(?!\s*\()" % "|".join(n.rstrip("_") for n in NAMES))


def _without_scripts(text: str) -> str:
    """The template without its <script> blocks (plain string search: these are our own files, not untrusted HTML)."""
    out, low, i = [], text.lower(), 0
    while True:
        j = low.find("<script", i)
        if j < 0:
            return "".join(out) + text[i:]
        out.append(text[i:j])
        k = low.find("</script", j)
        if k < 0:
            return "".join(out)
        i = low.find(">", k) + 1 or len(text)


def test_no_dict_method_names_as_values():
    hits = []
    for f in sorted(TEMPLATES.rglob("*.html")):
        text = _without_scripts(f.read_text(encoding="utf-8"))
        for expr in EXPR.findall(text):
            for m in BAD.finditer(expr):
                if m.group(0).split(".")[0] in ("request", "session", "loop", "config", "g"):
                    continue
                hits.append(f"{f.name}: {m.group(0)}")
    assert not hits, "use x['name'] for these keys:\n" + "\n".join(hits)
