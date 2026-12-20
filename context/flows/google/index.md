# Flow: Google (Drive inbox and Sheet copy)

**Summary.** Each account connects its own Google account and sets its own Drive folder and Sheet in Settings; nothing is shared between accounts or taken from `config.yaml`. A person drops a statement PDF into their Drive folder from any device. Every 30 minutes, or on "Sync now", Ka downloads new PDFs, checks them with the normal model-free import, and queues one import card per file in Pending. Imports approved in Pending or by `ka import`, and categories approved in Pending, are copied to a Google Sheet (a chat import or a terminal approval goes up with the next copy or Copy now); the local CSV stays the source of truth, so Google being down only delays the copy.

```mermaid
flowchart LR
    D[Drive statements folder] -->|every 30 min / Sync now| S[drive_inbox.sync_drive]
    S -->|prepare_import, no model| C[Pending card: statement]
    C -->|Import| A[approve_statement<br/>prepare_import again + commit_import]
    A --> CSV[(transactions.csv)]
    A --> P[sheet_copy.push_from_config]
    P --> G[Google Sheet: Statements, Transactions tabs]
```

## Worked example

1. The person connects once: Settings > Connected accounts > Google > Connect (or `ka --user NAME google login`). `api/google.py` keeps one `oauth.GoogleAuth` per account (`app.state.google_auths`), so tokens, status and Disconnect never cross accounts. It runs the OAuth flow with PKCE; the callback URL is built from the address the browser used (`X-Forwarded-Proto`/`X-Forwarded-Host` when the tailnet proxy forwards it), checks the `state` it issued, then stores the refresh token in `users/<id>/local/google/token.json` (mode 0600). Scopes: `drive.readonly`, `spreadsheets`, `openid`, `userinfo.email`. Below that, the person enters the Drive folder id and Sheet id; `PUT /api/google/settings` writes them to `users/<id>/settings.yaml` and commits. Its buttons (Connect, Reconnect, Disconnect, Sync now, Copy now, Save) are small core `Button`s; while one runs it says what it is doing ("Syncing", "Copying", "Disconnecting", "Saving").
2. The statement import loop (`server/loops/builtin.py`, every 180 minutes per account) reads the folder; while loops are paused nothing reads it, and Settings > Sync now still calls `run_sync` by hand. `run_sync` builds `ApiDrive` (Drive API v3 through `google-api-python-client`) and lists PDFs in that account's folder; with no folder set, `require_drive` raises `GoogleSetupMissing`: "Your Google Drive folder is not set up yet. Add it in Settings to import statements."
3. For an unseen file id, `sync_drive` downloads it into `statements_dir` (temp file, then rename), runs `prepare_import`, and adds a `statement` card with period, row count, money in and out as text, check failures and `already_imported`. The file id goes into `app_state.drive_seen`, so a renamed file is not fetched again.
4. Import on the card calls `approve_statement`: it re-runs `prepare_import` on the stored file, so a stale preview is never written, then `commit_import`. In the background, `push_from_config` replaces both Sheet tabs with every stored row (`valueInputOption=RAW`, so `-12.30` stays text), and category suggestions run.


## Why this way

- **Direct APIs, not Google's MCP servers.** The Workspace MCP Developer Preview rejects Gmail accounts. `DriveClient` and `SheetsClient` are Protocols, so an MCP version can replace `ApiDrive` and `ApiSheets` later.
- **CSV first, Sheet as a copy.** Queries stay fast and offline; the Sheet is for viewing anywhere.
- **Whole-tab replace.** Recategorising changes old rows; rewriting the tab is simpler than diffing and recreates a deleted tab.


## More

[Routes and failure cases](routes-and-failures.md): the seven `/api/google/*` routes, and what Settings shows when a token is revoked, Google is offline, a file fails or a Sheet is gone.

Source: `server/integrations/google/{oauth,drive,sheets}.py`, `server/finance/{drive_inbox,sheet_copy}.py`, `server/api/google.py`, `ui/src/features/settings/GoogleSection.tsx`, `ui/src/features/pending/StatementCard.tsx`.
