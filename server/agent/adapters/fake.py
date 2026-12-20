from server.agent.core import Reply


class FakeAdapter:
    """Scripted replies for tests and evals; records the messages of every call."""

    def __init__(self, replies: list[Reply]) -> None:
        self.replies = list(replies)
        self.calls: list[list[dict]] = []
        self.tools: list[list[dict]] = []
        self.tool_choices: list[str | None] = []

    def complete(
        self, messages: list[dict], tools: list[dict], tool_choice: str | None = None
    ) -> Reply:
        self.calls.append([dict(m) for m in messages])
        self.tools.append(tools)
        self.tool_choices.append(tool_choice)
        assert self.replies, "FakeAdapter script exhausted"
        return self.replies.pop(0)
