# Loops: agent tasks and routes

Part of the [loops](index.md) flow.

## Agent tasks

A task Ka or the person creates (`loops_schedule_task`, risky, approved in chat; or `POST /api/loops`) runs its brief through the normal `run_turn` (`server/agent/turn.py`, over the [core loop](../agent-core/index.md)) in a fresh conversation with only its toolkits loaded; it runs on `models.reasoning` (falls back to `models.chat`), and finance data marks it private like a chat. A loop run never sees `loops_schedule_task` or `remember` (`HEADLESS_HIDDEN`), so it cannot make more loops or write into every future prompt with no one watching. The loop passes `queue_risky`, so no one is asked mid-run: every risky call becomes a `tool_write` card with its diff (marked `after_untrusted` when outside text was read), and approving it in Pending re-runs the tool on current data and applies it only if it still proposes exactly the diff the card showed; otherwise the card is updated to the new diff for another look (`approve_tool_write`). `BudgetAdapter` counts every model call and its cost against the limits, including the page summariser's (through `ToolContext.wrap_adapter`); tool calls are counted through the loop's events.


## Routes

All need a session.

| Route | Does |
|---|---|
| `GET /api/loops`, `POST /api/loops` | list; create an agent loop (at most 10 active) |
| `PATCH /api/loops/{id}`, `DELETE /api/loops/{id}` | pause, resume or switch mode; delete (not built-ins) |
| `GET /api/loops/{id}/runs` | that loop's runs |
| `POST /api/loops/{id}/run` | start a run now; 202 |
| `PUT /api/loops/paused` | the account's Pause all loops switch |
