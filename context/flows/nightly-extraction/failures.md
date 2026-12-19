# Nightly extraction: failure cases

| Case | Result |
|---|---|
| Reply holds no JSON array | logged as `unreadable`, chat not marked done; then `AdapterError` with user text, and the day is retried. An empty array is "0 facts found", not an error |
| Item topic not `^[a-z][a-z_]{1,30}$` | item dropped, warning logged; the day still completes |
| Provider down for a conversation | others continue; then `AdapterError`, so the day is not recorded and is retried. Chats that succeeded are listed in `app_state` `extraction_done:<day>` and skipped on the retry (and on a manual `ka extract` of that day), so no reworded duplicates |
| Any failure in a scheduled run (key missing, provider down, data repo unreadable) | activity line `extraction failed: ...` (only the adapter's user copy, else "Something went wrong. Try again."; the exception goes to the log), day not recorded, retried next run |
| Private conversation | extracted by `models.extraction` like any chat, traced without content; an item containing a digit is dropped, because approved memories reach every system prompt |
| Server off for weeks | only the last 7 days are extracted |

Back to [nightly extraction](index.md).
