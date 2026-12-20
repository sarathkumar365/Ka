import json
import threading
import time

from server.agent.core import AdapterError, Reply, ToolCall
from tests.conftest import git

PATCH = json.dumps({"target": "account", "op": "update", "key": "A-01", "fields": {"label": "Zed"}})
LOAD = Reply(tool_calls=[ToolCall("0", "load_toolkit", '{"name": "profile"}')])


def frames(client, body):
    """POST /api/chat and return [(event, data)]. TestClient buffers the whole stream."""
    out = []
    with client.stream("POST", "/api/chat", json=body) as r:
        assert r.status_code == 200
        event = None
        for line in r.iter_lines():
            if line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: "):
                out.append((event, json.loads(line[6:])))
    return out


def answer_approvals(client, approve, results):
    """Stand-in for the browser: answer every approval twice, record both status codes."""
    broker = client.app_state.broker

    def run():
        deadline = time.time() + 5
        while time.time() < deadline:
            for i in broker.open_ids():
                a = client.post(f"/api/approvals/{i}", json={"approve": approve}).status_code
                b = client.post(f"/api/approvals/{i}", json={"approve": approve}).status_code
                results.append((a, b))
                return
            time.sleep(0.01)

    t = threading.Thread(target=run)
    t.start()
    return t


def test_answer_turn_streams_events_in_order(make_client, db):
    replies = [LOAD, Reply(tool_calls=[ToolCall("1", "profile_get", "{}")]), Reply(text="Hello there")]
    names = [e for e, _ in frames(make_client(replies), {"text": "who am I?"})]
    assert names == ["conversation", *["tool_call", "tool_result"] * 2, "answer", "done"]
    [conv] = db.list_conversations()
    roles = [m["role"] for m in db.messages(conv.id)]
    assert roles == ["user", *["assistant", "tool"] * 2, "assistant"]
    assert [a.kind for a in db.list_activity()] == ["read", "read"]


def test_approval_applied_once_and_second_answer_is_404(make_client, cfg):
    before = int(git(cfg.data_repo, "rev-list", "--count", "HEAD"))
    client = make_client(
        [LOAD, Reply(tool_calls=[ToolCall("1", "profile_propose_change", PATCH)]), Reply(text="ok")]
    )
    results: list = []
    t = answer_approvals(client, True, results)
    ev = frames(client, {"text": "relabel"})
    t.join()
    assert results == [(200, 404)]
    assert "approval" in [e for e, _ in ev]
    assert int(git(cfg.data_repo, "rev-list", "--count", "HEAD")) == before + 1


def test_declined_approval_changes_nothing(make_client, cfg):
    before = git(cfg.data_repo, "rev-list", "--count", "HEAD")
    client = make_client(
        [LOAD, Reply(tool_calls=[ToolCall("1", "profile_propose_change", PATCH)]), Reply(text="ok")]
    )
    t = answer_approvals(client, False, [])
    ev = frames(client, {"text": "relabel"})
    t.join()
    assert git(cfg.data_repo, "rev-list", "--count", "HEAD") == before
    result = [d for e, d in ev if e == "tool_result"][-1]["result"]
    assert "declined" in result


def test_unanswered_approval_times_out_and_declines(make_client, cfg):
    before = git(cfg.data_repo, "rev-list", "--count", "HEAD")
    client = make_client(
        [LOAD, Reply(tool_calls=[ToolCall("1", "profile_propose_change", PATCH)]), Reply(text="ok")],
        approval_timeout=0.2,
    )
    ev = frames(client, {"text": "relabel"})
    assert ev[-1][0] == "done"
    assert git(cfg.data_repo, "rev-list", "--count", "HEAD") == before


def test_provider_error_becomes_error_event_and_chat_stays_usable(make_client, db):
    class Down:
        def complete(self, messages, tools, tool_choice=None):
            raise AdapterError("provider reports no credits remaining", user="The model provider has no credits left.")

    client = make_client(factory=Down)
    ev = frames(client, {"text": "hi"})
    assert ev[1][0] == "error" and "no credits" in ev[1][1]["message"]
    [conv] = db.list_conversations()
    assert db.messages(conv.id)[0]["content"] == "hi"
    ev2 = frames(client, {"conversation_id": conv.id, "text": "again"})
    assert ev2[-1][0] == "done"


def test_running_turn_409_and_a_restart_frees_it(make_client, db):
    client = make_client()
    assert (
        client.post("/api/chat", json={"conversation_id": "C-nope", "text": "x"}).status_code == 404
    )
    now = __import__("datetime").datetime.now()
    cid, _ = db.start_turn(None, {"role": "user", "content": "x"}, None, [], now, 2)
    r = client.post("/api/chat", json={"conversation_id": cid, "text": "y"})
    assert (r.status_code, r.json()["detail"]) == (409, "a turn is already running in this conversation")
    restarted = make_client([Reply(text="ok")])  # a new app: the cut-off turn is cleared
    ev = frames(restarted, {"conversation_id": cid, "text": "y"})
    assert ev[-1][0] == "done"


def test_closing_the_stream_mid_approval_frees_the_conversation_quickly(make_client, db):
    """Disconnect must cancel the waiting approval, not wait out the 600 s timeout."""
    import asyncio

    client = make_client(
        [LOAD, Reply(tool_calls=[ToolCall("1", "profile_propose_change", PATCH)]), Reply(text="ok")],
        approval_timeout=30,
    )
    app = client.app
    body = json.dumps({"text": "relabel"}).encode()

    def running() -> int:
        return db.conn.execute("select count(*) from turns").fetchone()[0]

    async def scenario():
        seen, gone = asyncio.Event(), asyncio.Event()
        sent_body = False

        async def receive():
            nonlocal sent_body
            if not sent_body:
                sent_body = True
                return {"type": "http.request", "body": body, "more_body": False}
            await gone.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            if message["type"] == "http.response.body" and b"approval" in message.get("body", b""):
                seen.set()

        scope = {
            "type": "http",
            "method": "POST",
            "path": "/api/chat",
            "raw_path": b"/api/chat",
            "query_string": b"",
            "root_path": "",
            "scheme": "http",
            "http_version": "1.1",
            "server": ("localhost", 80),
            "client": ("127.0.0.1", 1),
            "headers": [
                (b"host", b"localhost"),
                (b"content-type", b"application/json"),
                (b"cookie", f"ka_session={client.cookies['ka_session']}".encode()),
                (b"content-length", str(len(body)).encode()),
            ],
        }
        task = asyncio.create_task(app(scope, receive, send))
        await asyncio.wait_for(seen.wait(), 5)
        gone.set()
        for _ in range(40):  # up to 4 s, far below the 30 s approval timeout
            if not running():
                break
            await asyncio.sleep(0.1)
        await asyncio.wait_for(task, 5)
        return not running()

    assert asyncio.run(scenario())


def test_a_failing_end_turn_still_ends_the_stream_and_frees_the_chat(make_client, db, monkeypatch):
    import sqlite3

    from server.store.db import Db

    real, calls = Db.end_turn, []

    def flaky(self, conv_id):
        calls.append(conv_id)
        if len(calls) == 1:
            raise sqlite3.OperationalError("database is locked")
        real(self, conv_id)

    monkeypatch.setattr(Db, "end_turn", flaky)
    client = make_client([Reply(text="one"), Reply(text="two")])
    ev = frames(client, {"text": "hi"})
    assert ev[-1][0] == "done"
    cid = next(d["id"] for e, d in ev if e == "conversation")
    assert frames(client, {"conversation_id": cid, "text": "again"})[-1][0] == "done"


def test_developer_detail_never_reaches_the_error_frame(make_client, db):
    class Bad:
        def complete(self, messages, tools, tool_choice=None):
            raise AdapterError("model call failed: BadRequestError (field x)")

    ev = frames(make_client(factory=Bad), {"text": "hi"})
    assert ev[1][1]["message"] == "Something went wrong. Try again."
    assert all("BadRequestError" not in a.text for a in db.list_activity())


def test_missing_key_frame_is_plain_copy(make_client):
    class NoKey:
        def complete(self, messages, tools, tool_choice=None):
            raise AdapterError(
                "OPENAI_API_KEY not set",
                user="The chat model is not set up. Check the server settings.",
            )

    ev = frames(make_client(factory=NoKey), {"text": "hi"})
    assert ev[1][1]["message"] == "The chat model is not set up. Check the server settings."


def test_edit_resends_and_history_shows_the_edited_thread(make_client, db):
    from server.agent.adapters.fake import FakeAdapter

    model = FakeAdapter([LOAD, Reply(text="first"), Reply(text="second")])  # one script, both turns
    client = make_client(factory=lambda: model)
    [(_, conv)] = [f for f in frames(client, {"text": "hi"}) if f[0] == "conversation"]
    items = client.get(f"/api/conversations/{conv['id']}").json()["items"]
    user_id = next(i["id"] for i in items if i["kind"] == "user")
    assert conv["message_id"] == user_id
    frames(client, {"conversation_id": conv["id"], "text": "hello", "edit_of": user_id})
    items = client.get(f"/api/conversations/{conv['id']}").json()["items"]
    said = [(i["kind"], i["text"]) for i in items if i["kind"] in ("user", "assistant")]
    assert said == [("user", "hello"), ("assistant", "second")]
    seen = [m.get("content") for m in model.calls[-1] if m["role"] != "system"]
    assert seen[-1].endswith(" hello") and "first" not in seen  # the edited thread only
    assert not any(str(c).endswith(" hi") or c == "hi" for c in seen)
    assert [c.title for c in db.list_conversations()] == ["hello"]


def test_edit_of_unknown_message_is_404(make_client, db):
    client = make_client([LOAD, Reply(text="first")])
    [(_, conv)] = [f for f in frames(client, {"text": "hi"}) if f[0] == "conversation"]
    before = db.conn.execute("select count(*) from messages").fetchone()[0]
    r = client.post(
        "/api/chat", json={"conversation_id": conv["id"], "text": "x", "edit_of": 99999}
    )
    assert (r.status_code, r.json()["detail"]) == (404, "That message can't be edited.")
    assert db.conn.execute("select count(*) from messages").fetchone()[0] == before
    assert client.post("/api/chat", json={"text": "x", "edit_of": 1}).status_code == 422


def test_to_items_pairs_user_ids_past_empty_rows():
    from server.api.conversations import to_items

    msgs = [
        {"role": "user", "content": ""},
        {"role": "user", "content": "a"},
        {"role": "assistant", "content": "b"},
    ]
    items = to_items(msgs, [7], {}, [1, 2])
    assert items[0] == {"kind": "user", "text": "a", "id": 2}


def test_history_items_keep_the_models_order_and_drop_skipped_calls():
    """Text a reply wrote comes before that reply's tool calls, and a call that never ran (its
    result starts "skipped:") is not a step; the UI test lays out the same fixture."""
    import json
    from pathlib import Path

    from server.api.conversations import to_items

    fixture = Path(__file__).parents[2] / "ui/src/features/chat/history.fixture.json"
    f = json.loads(fixture.read_text())
    assert to_items(f["messages"], f["assistant_ids"], {}, f["user_ids"]) == f["items"]


def test_streaming_flag_sends_joined_deltas_before_answer(make_client, cfg, monkeypatch):
    from server.agent.adapters.fake import FakeAdapter
    from server.api import chat

    text = "one two three four five six"  # 27 characters, 14 pieces of 2
    clock = iter(i * 0.01 for i in range(10_000))
    monkeypatch.setattr(chat, "monotonic", lambda: next(clock))
    cfg.flags["streaming"] = True
    ev = frames(make_client(factory=lambda: FakeAdapter([Reply(text=text)], chunk=2)), {"text": "hi"})
    names = [e for e, _ in ev]
    deltas = [d["text"] for e, d in ev if e == "delta"]
    assert "".join(deltas) == text
    assert 1 < len(deltas) < 14  # joined, but still more than one
    assert names.index("answer") > max(i for i, n in enumerate(names) if n == "delta")
    cfg.flags["streaming"] = False
    ev = frames(make_client(factory=lambda: FakeAdapter([Reply(text=text)], chunk=2)), {"text": "hi"})
    assert "delta" not in [e for e, _ in ev]


def test_held_delta_goes_out_when_nothing_follows():
    import queue

    from server.api.chat import IDLE, DeltaJoiner

    out: queue.Queue = queue.Queue()
    out.put(("delta", {"text": "Let me "}))
    out.put(("delta", {"text": "check"}))
    j = DeltaJoiner(out)
    assert j.next() == ("delta", {"text": "Let me check"})  # no later event needed
    assert j.next(poll=0.01) is IDLE
    out.put(("answer", {"text": "x"}))
    out.put(None)
    assert j.next() == ("answer", {"text": "x"}) and j.next() is None
