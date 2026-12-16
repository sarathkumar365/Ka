import time

import pytest

from server.sandbox import SandboxError, run_limited


def _slow(seconds: float) -> str:
    time.sleep(seconds)
    return "done"


def _fails() -> None:
    raise ValueError("bad file")


def test_a_hung_parser_is_killed_and_errors_come_back():
    assert run_limited(_slow, 0, timeout=30) == "done"
    start = time.monotonic()
    with pytest.raises(SandboxError, match="too long"):
        run_limited(_slow, 60, timeout=1)
    assert time.monotonic() - start < 10
    with pytest.raises(ValueError, match="bad file"):
        run_limited(_fails)
