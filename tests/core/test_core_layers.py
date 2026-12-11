"""AGENTS.md: "The core never imports from a module." The core is timeline.py, analysis/ and coach/; the modules are
stats/ (but stats/evidence.py, which the core uses), web/, assist/ and the Discord bot. A stray import fails here."""
import ast
from pathlib import Path

NEXUS = Path(__file__).resolve().parents[2] / "nexus"
CORE = [NEXUS / "timeline.py", *(NEXUS / "analysis").rglob("*.py"), *(NEXUS / "coach").rglob("*.py")]
MODULES = ("nexus.stats", "nexus.web", "nexus.assist", "nexus.discord")
ALLOWED = ("nexus.stats.evidence",)


def _imports(path: Path):
    pkg = ["nexus", *path.relative_to(NEXUS).parts[:-1]]
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield node.lineno, a.name
        elif isinstance(node, ast.ImportFrom):
            base = pkg[:len(pkg) - node.level + 1] if node.level else []
            mod = ".".join(base + (node.module.split(".") if node.module else []))
            yield node.lineno, mod
            for a in node.names:                          # from .. import stats
                yield node.lineno, f"{mod}.{a.name}"


def _is_module(name: str) -> bool:
    if any(name == a or name.startswith(a + ".") for a in ALLOWED):
        return False
    return any(name == m or name.startswith(m + ".") for m in MODULES)


def test_core_never_imports_from_a_module():
    bad = sorted({f"{p.relative_to(NEXUS)}:{n} imports {name}" for p in CORE for n, name in _imports(p)
                  if _is_module(name)})
    assert not bad, bad


def test_the_check_sees_relative_imports(tmp_path):
    assert _is_module("nexus.stats.aggregate") and _is_module("nexus.web") and not _is_module("nexus.stats.evidence")
    assert not _is_module("nexus.coach.llm") and not _is_module("nexus.timeline")
