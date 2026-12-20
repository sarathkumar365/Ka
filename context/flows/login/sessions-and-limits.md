# Flow: sessions, limits and failure cases

Part of [accounts, sign-up and login](index.md).

## Why this way

- **Opaque ids, not usernames, for folders and rows.** A recycled username never inherits an old folder, and paths do not reveal names.
- **Server-side sessions, not JWT.** Logout and expiry are a row delete.
- **Limits per address and username.** Five wrong passwords block that pair for 15 minutes, and one address may try 20 sign-ins in 10 minutes. There is no block per username alone (an earlier 50-an-hour one was removed), so nobody can lock another person out by guessing at their name. uvicorn reads `X-Forwarded-For` only from the local tailnet proxy and keeps the proxy's own (last) entry; `client_ip` (`server/auth/clientip.py`) then sees that address.
- **Sign-up closes after the first account.** Ka holds bank statements and spends the owner's model credits, so on a public address an open door is the biggest risk. `_signup_open` (`server/api/auth.py`) allows sign-up while no account has ever existed (`app_state` key `signup_closed`, so deleting the last account or restoring an empty database does not reopen it) or while `open_signup` is on; the check and the insert run under one lock, so two first sign-ups cannot both get in. `/api/auth/status` returns `signup`, and the welcome and login screens hide Create account when it is false. Alternatives were invite codes and an owner-only admin screen; both add UI for a one-person setup, and the flag can be turned on for a moment to add family.
- **Session housekeeping.** Signing in replaces any session cookie already on the device; an hourly job (`purge_expired`) deletes expired sessions; `POST /api/auth/logout` deletes the current one.

## Failure cases

| Case | Result |
|---|---|
| No or expired cookie on `/api/*` | 401 `not signed in`; the UI goes to login and keeps the unsent text for the same account |
| Username taken | 409 `that username is taken` |
| Sign-up after the first account, `open_signup` off | 403 `sign-up is closed; ask the owner for an account` |
| Sixth sign-up from one address within an hour | 429 |
| Five wrong passwords from one address | 429 for that address and username for 15 minutes; other addresses still work |
| 21st sign-in attempt from one address within 10 minutes | 429 |
| Folder for the new account cannot be made | 500, the account row is removed, nothing half made |
| Another account signs in on the same tab | earlier account's saved place and draft are dropped |
| Owner removes an account | `ka users delete USERNAME` (type the name to confirm): the account, its sessions and every database row with its `user_id` go; its folder `users/<id>/` stays for the owner to remove; restart `ka serve` so its scheduled loops stop |
| CLI with several accounts and no `--user` | `error: several accounts: pass --user USERNAME`; `ka check` instead checks every account, one line each, and exits 1 if any fails |

Source: `server/auth/*`, `server/api/auth.py`, `server/api/deps.py`, `server/users.py`, `server/cli.py`
