# Flow: nightly extraction

**Summary.** `ka extract` reads one day's saved conversations, asks the model what lasting facts the person revealed, and queues them as pending. Nothing reaches memory until that person approves. `ka serve` runs it every `extraction.every_hours` (default 1) for every account, catching each one up to its own local yesterday (never past the server's yesterday, because messages are stamped in server time); `ka --user NAME extract` still runs one day by hand.

```mermaid
flowchart LR
    S[scheduler: every N hours per account + run at start] --> C[catch_up_extraction<br/>days after app_state.last_extraction_day]
    C --> D
    D[Db.conversations_on day] --> T[owner's messages only, per chat]
    T --> M[adapter.complete, no tools]
    M --> J[parse JSON array]
    J --> Q[queue_memory: dedupe, replace by topic]
    Q --> P[(pending table)]
```

## Worked example

Chat on 2031-04-05: "I moved to Lisbon". `extract_memories` builds the transcript (`_transcript`, owner lines only), lists active memories as `id [topic]: text` in the instruction, and calls the model once per conversation so each pending item keeps its `source` conversation id. The reply is parsed by slicing from the first `[` to the last `]` (models wrap JSON in prose or fences). Each item goes through `pending.queue_memory`; duplicates of active memory or of an already queued item are skipped. Each item carries a `topic`; when that topic already has an active entry the model rewrites the whole topic and `queue_memory` sets `replaces` to that entry, so approval retires and replaces in one commit. An entry with no topic (older data) is listed as "(no topic)"; a contradicting item names it in `replaces` and gets a topic, which the entry takes over at approval. An item with a malformed topic is dropped with a warning.

Scheduling: `create_app` (only when `ka serve` passes `start_scheduler=True`) registers an APScheduler interval job (`extraction.every_hours`) and a one-time run at start, both wrapped in `for_each_account` (`server/jobs.py`): each account runs in its own `user_config`, under its own lock, and one account failing is logged without stopping the others. `nightly_job` calls `catch_up_extraction` with the account's local today (`users.local_today`, from `profile.timezone`), so it runs each day after that account's `last_extraction_day` up to its local yesterday, at most 7, and records each finished day; a day never runs twice. With no record yet it runs yesterday only.

## Why this way

- **APScheduler in the server, not cron.** The job needs the same config and database as the app, and must catch up after the laptop slept; `coalesce` runs a missed slot once.
- **Catch-up off the boot path.** It runs in the scheduler thread, so a slow or missing model never delays the server or stops it from starting.

- **Only the owner's words are evidence.** Assistant text and tool results are left out: Ka's own output (profile, jobs, finance rows) was being re-learned as new facts (KA-004), and it keeps finance output off a cloud model.
- **Topic, not contradiction.** The model rewrites a whole topic; code maps topic to the entry to replace, so no id guessing.
- **Every N hours, configurable.** A shorter interval makes a finished day land sooner, but each run still only catches up to yesterday: today is never extracted, because it is not over. Same-day learning comes from `remember` in chat (KA-005).
- **One call per conversation, not per day.** Source accuracy beats a few cents.

## Failure cases

| Case | Result |
|---|---|
| Reply is not JSON | 0 queued, no crash |
| Item topic not `^[a-z][a-z_]{1,30}$` | item dropped, warning logged; the day still completes |
| Provider down for a conversation | others continue; then `AdapterError`, so the day is not recorded and is retried. Chats that succeeded are listed in `app_state` `extraction_done:<day>` and skipped on the retry (and on a manual `ka extract` of that day), so no reworded duplicates |
| Flag off | `ka extract` exits 2 with a message; no schedule |
| Any failure in a scheduled run (key missing, provider down, data repo unreadable) | activity line `extraction failed: ...` (only the adapter's user copy, else "Something went wrong. Try again."; the exception goes to the log), day not recorded, retried next run |
| Private conversation | extracted by `models.extraction` like any chat, traced without content; an item containing a digit is dropped, because approved memories reach every system prompt |
| Server off for weeks | only the last 7 days are extracted |

Interview questions: [nightly-extraction.interview.md](interview/nightly-extraction.interview.md)
