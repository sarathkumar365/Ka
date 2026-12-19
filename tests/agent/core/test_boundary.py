import ast
import sys
from pathlib import Path

CORE = Path(__file__).resolve().parents[3] / "server" / "agent" / "core"


def _module_of(path: Path) -> str:
    return ".".join(path.relative_to(CORE.parents[2]).with_suffix("").parts)


def imports_in(source: str, module: str) -> set[str]:
    """Absolute names a file imports; `module` is the file's own dotted name, so relative
    imports resolve against its package."""
    package = module.split(".")[:-1]
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - (node.level - 1)]
                found.add(".".join([*base, *([node.module] if node.module else [])]))
            else:
                found.add(node.module or "")
    return found


def _imported_modules() -> set[str]:
    found: set[str] = set()
    for path in CORE.rglob("*.py"):
        found |= imports_in(path.read_text(), _module_of(path))
    return found


def _offends(name: str) -> bool:
    return (
        name.split(".")[0] not in sys.stdlib_module_names
        and name != "server.agent.core"
        and not name.startswith("server.agent.core.")
    )


def test_relative_import_out_of_core_is_flagged():
    names = imports_in("from ..tools import REGISTRY\n", "server.agent.core.x")
    assert names == {"server.agent.tools"} and _offends("server.agent.tools")
    inside = imports_in("from .types import X\n", "server.agent.core.x")
    assert inside == {"server.agent.core.types"} and not _offends("server.agent.core.types")


def test_core_imports_only_stdlib_and_itself():
    offenders = {name for name in _imported_modules() if _offends(name)}
    assert offenders == set()


def test_core_exports_the_loop_types():
    from server.agent.core import (  # noqa: F401
        Adapter,
        AdapterError,
        PendingWrite,
        Reply,
        ToolCall,
        ToolInfo,
        Usage,
    )


def test_core_text_names_no_ka_tool():
    """Ka's tool names belong to the harness; the core must read the same in any system."""
    words = ("propose_memory", "remember", "load_toolkit")
    hits = {(p.name, w) for p in CORE.rglob("*.py") for w in words if w in p.read_text()}
    assert hits == set()
