import ast
import sys
from pathlib import Path

CORE = Path(__file__).resolve().parents[3] / "server" / "agent" / "core"


def _imported_modules() -> set[str]:
    found: set[str] = set()
    for path in CORE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level:  # relative import: stays inside core
                    found.add("server.agent.core")
                else:
                    found.add(node.module or "")
    return found


def test_core_imports_only_stdlib_and_itself():
    offenders = {
        name
        for name in _imported_modules()
        if name.split(".")[0] not in sys.stdlib_module_names
        and name != "server.agent.core"
        and not name.startswith("server.agent.core.")
    }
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
