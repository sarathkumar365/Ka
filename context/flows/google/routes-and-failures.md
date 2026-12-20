# Google: routes and failure cases

Part of the [Google](index.md) flow.

## Routes

All need a session and flag `google`; each acts for the signed-in account only.

| Route | Does |
|---|---|
| `GET /api/google/status` | connected or not, the Google email, the last Drive sync and Sheet copy results |
| `GET /api/google/login` | starts the web sign-in (state kept 10 minutes, at most 5 per account) |
| `GET /api/google/callback` | finishes it; an unknown or expired state is refused |
| `POST /api/google/disconnect` | deletes the account's token |
| `POST /api/google/sync` | checks the Drive folder now |
| `POST /api/google/push` | copies transactions to the Sheet now |
| `PUT /api/google/settings` | saves the account's Drive folder and Sheet ids |


## Failure cases

| Case | Result |
|---|---|
| Not signed in, token revoked or expired | Settings shows "Not connected"; sync and copy record `Reconnect Google: ...` (any other failure records "Something went wrong. Try again."; Google not configured on the server records "Google isn't set up on this server."; the exception goes to the log, `failure_reason` in `oauth.py`), and Settings then offers Reconnect instead of Disconnect |
| Non-statement PDF in the folder | Skipped once with its reason in Settings; deleted locally |
| Same statement uploaded twice | `already_imported` is recomputed each time Pending loads; Import is disabled, and a server refusal closes the duplicate card (the card is a sage `file` `PendingCard` with a `Stats` strip of account, rows, money in and out, dates; Import shows "Importing" while it runs) |
| Two syncs at once (job and button) | One lock per account; one card per file; other accounts never wait |
| No Drive folder or Sheet set for this account | Sync, copy and the statement loop say it is not set up yet; nothing uses another account's |
| Sheet deleted or tab renamed | Copy fails with a status line and an activity row; the CSV is untouched; the next copy recreates tabs |
| One file fails to download | listed as "will retry"; other files still become cards; that file is tried again next sync |
| Offline | "Google unreachable", not "reconnect": the sign-in stays and Settings keeps showing the last status |
| Two Sheet copies at once | one lock per account; the store is read inside it, so the newest copy wins |

