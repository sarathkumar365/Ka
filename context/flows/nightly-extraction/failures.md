# Nightly extraction: failure cases

| Case | Result |
|---|---|
| Reply holds no JSON array | logged as `unreadable` in `extraction_log`, chat not marked done, its count kept in `app_state` `extraction_unreadable:<day>`; then `AdapterError` with user text, and the day is retried. On the third unreadable reply (`MAX_UNREADABLE`: the first try and two retries) the chat counts as done and the day finishes; its activity line ends `1 chat given up (reply unreadable)`. Before the cap, one chat the model could not answer blocked every later day and spent a model call each run (final review, 20 Dec). An empty array is "0 facts found", not an error |
| Item topic not `^[a-z][a-z_]{1,30}$` | item dropped, warning logged; the day still completes |
| Provider down for a conversation | others continue; then `AdapterError`, so the day is not recorded and is retried. Chats that succeeded are listed in `app_state` `extraction_done:<day>` and skipped on the retry (and on a manual `ka extract` of that day), so no reworded duplicates. A provider error never counts toward the unreadable cap: an outage always stops the day |
| Any failure in a scheduled run (key missing, provider down, data repo unreadable) | activity line `extraction failed: ...` (only the adapter's user copy, else "Something went wrong. Try again."; the exception goes to the log), day not recorded, retried next run |
| Private conversation | extracted by `models.extraction` like any chat, traced without content; an item containing a digit is dropped, because approved memories reach every system prompt |
| Server off for weeks | only the last 7 days are extracted |
| Log growth | every run, finished or not, drops `extraction_log` rows, and the `extraction_done:` and `extraction_unreadable:` state of days more than 30 days (`LOG_DAYS`) before the older of today and the day run (`Db.prune_extraction_log`), so a back-dated `ka extract --date` keeps the rows it just wrote and app_state does not grow a row a day forever |
| `ka extract --log --local` | prints the log; `--log` reads the database only, so no `models.local` is needed |

Back to [nightly extraction](index.md).
