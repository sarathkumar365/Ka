from datetime import datetime

from server.agent.routing import ModelChoice
from server.store.db import Db

NOW = datetime(2026, 12, 18, 10, 0)
MSG = {"role": "user", "content": "hi"}


def test_choice_written_with_the_turn_and_only_when_given(tmp_path):
    db = Db(tmp_path / "ka.db", "u1")
    cid, _ = db.start_turn(None, MSG, "c1", [], NOW, 2, ModelChoice("z-ai/glm-5.3", "high"))
    assert db.chat_choice(cid) == ModelChoice("z-ai/glm-5.3", "high")
    db.end_turn(cid)
    db.start_turn(cid, MSG, "c2", [], NOW, 2)  # no choice in the request: stored one stays
    assert db.chat_choice(cid) == ModelChoice("z-ai/glm-5.3", "high")
    db.end_turn(cid)
    db.start_turn(cid, MSG, "c3", [], NOW, 2, ModelChoice(None, None))  # back to the default
    assert db.chat_choice(cid) == ModelChoice(None, None)
