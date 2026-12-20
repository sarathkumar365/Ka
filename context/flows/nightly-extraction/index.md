# Flow: nightly extraction

**Summary.** `ka extract` reads one day's saved conversations, asks the model what lasting facts the person revealed, and queues them as pending. Nothing reaches memory until that person approves. `ka serve` runs it every `extraction.every_hours` (default 1) for every account, catching each one up to its own local yesterday (never past the server's yesterday, because messages are stamped in server time); `ka --user NAME extract` still runs one day by hand.

```mermaid
flowchart LR
    S[scheduler: every N hours per account + run at start] --> C[catch_up_extraction<br/>days after app_state.last_extraction_day]
    C --> D
    D[Db.conversations_on day] --> T[owner's messages only, per chat]
    T --> M[adapter.complete, no tools]
    M --> J[read JSON array]
    J --> Q[queue_memory: dedupe, replace by topic]
    Q --> P[(pending table)]
    M --> L[(extraction_log: text in, raw reply, counts)]
```

## Details

- **[Worked example](worked-example.md)**: one chat traced from transcript to pending card and log row, then how the scheduler picks the days.
- **[Failure cases](failures.md)**: provider down, unreadable replies (retried twice, then the chat is given up so later days are not blocked), bad topics, private chats, long gaps, log pruning.

## Why this way

- **APScheduler in the server, not cron.** The job needs the same config and database as the app, and must catch up after the laptop slept; `coalesce` runs a missed slot once.
- **Catch-up off the boot path.** It runs in the scheduler thread, so a slow or missing model never delays the server or stops it from starting.

- **Only the owner's words are evidence.** Assistant text and tool results are left out: Ka's own output (profile, jobs, finance rows) was being re-learned as new facts (KA-004), and it keeps finance output off a cloud model.
- **Topic, not contradiction.** The model rewrites a whole topic; code maps topic to the entry to replace, so no id guessing.
- **Every N hours, configurable.** A shorter interval makes a finished day land sooner, but each run still only catches up to yesterday: today is never extracted, because it is not over. Same-day learning comes from `remember` in chat (KA-005).
- **One call per conversation, not per day.** Source accuracy beats a few cents.
- **Own log, not only tracing.** Tracing is optional and drops content for private chats; zero facts must still be checkable, so what went in and came out stays in the account's own database, for the last 30 days.

Interview questions: [nightly-extraction.interview.md](../interview/nightly-extraction.interview.md)
