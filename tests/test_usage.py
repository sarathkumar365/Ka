from datetime import date

import pytest

from server.agent.adapters import FakeAdapter
from server.agent.core import AdapterError, Reply
from server.usage import DailyLimitAdapter, take_call


def test_daily_model_call_cap_per_account(ctx):
    small = ctx.config.model_copy(update={"daily_model_calls": 3})
    other = small.model_copy(update={"user_id": "someone_else"})
    day = date(2031, 4, 5)
    assert [take_call(small, day) for _ in range(4)] == [True, True, True, False]
    assert take_call(other, day) is True  # each account has its own count
    assert take_call(small, date(2031, 4, 6)) is True  # a new day starts over
    adapter = DailyLimitAdapter(FakeAdapter([Reply(text="hi")] * 3), small)
    with pytest.raises(AdapterError, match="daily limit"):
        for _ in range(5):
            adapter.complete([], [])


def test_limit_wrapper_reads_the_inner_model_live(ctx):  # the loop asks it before every call
    inner = FakeAdapter([])
    inner.model = "a"
    adapter = DailyLimitAdapter(inner, ctx.config)
    inner.model = "b"
    assert adapter.model == "b"
