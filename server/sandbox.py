"""Run a parser over an untrusted file in a child process with a time and memory cap.

A small PDF or zip can expand to gigabytes or loop for hours inside the parser. In a child
process the server survives it: the child is killed at the deadline, and on Linux its address
space is capped so it fails with MemoryError instead of taking the server down.
"""

import multiprocessing as mp
from collections.abc import Callable
from pathlib import Path
from typing import Any

TIMEOUT = 60.0  # seconds for one file
MEMORY = 1024 * 1024 * 1024  # bytes the child may add to its address space (Linux only)


class SandboxError(Exception):
    """The file was too big or too slow to read. Safe to show the owner."""


def _address_space() -> int:
    """Bytes of address space this process already holds (Linux), else 0."""
    try:
        import os

        pages = int(Path("/proc/self/statm").read_text().split()[0])
        return pages * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError, IndexError):
        return 0


def _child(conn, memory: int, fn: Callable, args: tuple) -> None:
    try:
        import resource

        # RLIMIT_AS counts reserved space too (thread stacks, malloc arenas, the libraries the
        # parser imported to get here), so the cap is what is held now plus `memory`.
        limit = _address_space() + memory
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    except (ImportError, ValueError, OSError):
        pass  # macOS does not enforce RLIMIT_AS; the deadline still applies
    try:
        conn.send((True, fn(*args)))
    except BaseException as e:  # noqa: BLE001  sent back and raised in the parent
        try:
            conn.send((False, e))
        except Exception:  # noqa: BLE001  the exception itself would not pickle
            conn.send((False, SandboxError(type(e).__name__)))
    finally:
        conn.close()


def run_limited(fn: Callable, *args: Any, timeout: float = TIMEOUT, memory: int = MEMORY) -> Any:
    """fn(*args) in a fresh process. Its exceptions are raised here; a timeout or a crash
    (out of memory) raises SandboxError. fn must be a module-level function."""
    # spawn, never fork: the server has threads, and a forked child can inherit a held lock.
    ctx = mp.get_context("spawn")
    parent, child = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=_child, args=(child, memory, fn, args), daemon=True)
    proc.start()
    child.close()
    try:
        if not parent.poll(timeout):
            raise SandboxError("took too long to read")
        try:
            ok, value = parent.recv()
        except EOFError:
            raise SandboxError("ran out of memory while reading") from None
    finally:
        if proc.is_alive():
            proc.kill()
        proc.join(5)
        parent.close()
    if ok:
        return value
    if isinstance(value, MemoryError):
        raise SandboxError("ran out of memory while reading") from None
    raise value
