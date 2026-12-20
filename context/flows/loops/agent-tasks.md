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

## UI

`/loops` (`ui/src/features/loops/*`, from the Sidebar and Settings) lists compact rows (`TaskRow`: trigger, next and last run, Active and Shadow chips, Run with a busy ring, a ⋯ menu). The menu pauses, switches shadow/direct (confirm before direct), shows runs with the approval counts and the could-go-direct hint (five approvals, no rejections), and deletes (confirm; not built-ins). The newest finished action decides what a row shows: a failure stays until a later action on that task succeeds. New task opens `NewTaskForm`. Settings has the Pause all loops switch; Pending shows `tool_write` and `alert` cards (`ui/src/features/pending/LoopCards.tsx`); see `flows/pending.md`.

Source: `ui/src/features/loops/*`, `ui/src/features/pending/LoopCards.tsx`, `server/loops/*`, `server/api/loops.py`, `server/toolkits/core/schedule.py`, `server/memory/pending.py`, `server/api/app.py`, `server/cli.py`
