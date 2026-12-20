# Chat: failure cases

Part of the [chat](index.md) flow.

## Failure cases

| Case | Result |
|---|---|
| Third chat turn of one account while two are running | 429 "Another chat is still answering. Try again in a moment."; other accounts unaffected |
| Approval never answered (tab closed) | declined after `approval_timeout` (600 s) or when the stream closes; nothing written |
| Approval answered twice | second call gets 404; change applied once |
| Provider error (no credits, timeout) | `error` frame with the readable message; user message and its files stay saved |
| Second turn in a running conversation (another tab) | 409 "a turn is already running in this conversation"; nothing saved |
| Same `client_id` sent again | 409 "This message was already sent."; one turn ran |
| Server restarted mid-turn | `turns` rows cleared at start; the chat takes a new message |
| Freeing the chat fails at the end of a turn (database locked) | logged and tried once more on a fresh connection; the stream ends with `done` either way |
| Attachment id of another account or another chat | 404; the claim rolls back, no conversation is created |
| No text and no attachment | 422 |
| Text over 8000 characters | 422, first `msg` is the too-long copy; the thread shows it without the `Value error, ` prefix |
| Model not offered, or effort the model does not list | 422 `That model is not offered.` / `That model does not take this thinking level.`; nothing saved |
| Web search off | the system prompt says so; the model answers that web search is off instead of offering to look things up |
| Edit refused (the message was superseded in another tab, or belongs to another chat), or the stream fails before its `conversation` frame | the page reloads the chat's history (`openChat`, the same path as opening a chat) so it matches the database, then shows the error (404 `That message can't be edited.` through `errorText`) under it and puts the edited words back in the composer (`fill`) |
| Unexpected exception | `error` frame "Something went wrong. Try again."; details stay in the server log |
| `AdapterError` | `error` frame carries only its `user` copy (no credits, model not answering, no key, daily cap, cut off), else "Something went wrong. Try again."; the detail (type and field names) goes to the log and never to the browser or the activity log |
| Any failure before the stream opens (`errorText` in `ui/src/lib/api.ts`) | 4xx: the server's text; 5xx or anything unknown: "Something went wrong. Try again."; fetch itself failed (`NetworkError`, set in `send`): "Connection lost."; any other `TypeError` is generic; never a stack, raw JSON or a browser error message |
