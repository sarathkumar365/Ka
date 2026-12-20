# Flow: accounts, sign-up and login

**Summary.** Ka is a platform: the first person to reach it creates the owner account on the home screen (later sign-ups need the `open_signup` flag), goes through onboarding, and signs in later from any device with a username and password. Each account gets an opaque id (`u_` + 12 hex), its own folder `users/<id>/` in the shared data repo and its own SQLite rows; a server-side session in an HttpOnly cookie decides which account every `/api` request acts for. Auth lives in `server/auth/` so JWT or an outside provider can replace it later.

```mermaid
flowchart LR
    W[/welcome/] --> SU[/signup/] --> S[POST /api/auth/signup]
    W --> LI[/login/] --> L[POST /api/auth/login]
    S --> U[create_user: u_ id, argon2 hash]
    U --> F[start_user_space: starter files, one commit]
    F --> K[new_session -> ka_session cookie]
    L -->|limits per address and username| K
    R[any /api request] --> M[require_session]
    M -->|resolve token, slide expiry| Q[request.state.cfg = user_config]
    M -->|no or expired session| X[401]
```

## Worked example

A new person opens Ka. `Shell` sees no signed-in user and sends them to `/welcome` (`ui/src/features/auth/WelcomePage.tsx`): the empty-chat Ka entity, **Create account** and **Sign in**. Create account opens `/signup` (step 1 of 6; the onboarding page shows steps 2 to 6). `POST /api/auth/signup` (`server/api/auth.py`) counts the attempt against the address (5 per hour), then `create_user` (`server/auth/users.py`) checks the username rule, stores an Argon2id hash (`argon2-cffi`) under a random id, and answers "that username is taken" for a duplicate. `start_user_space` (`server/users.py`) copies `server/users_starter/` into `users/<id>/` and commits it under the repo lock; if that fails, the user row is deleted again. `on_user_created` adds the account's built-in loop tasks, and `new_session` sets the cookie: `secrets.token_urlsafe(32)`, only its SHA-256 stored, `HttpOnly; SameSite=Lax; Path=/`, plus `Secure` except on plain `http://localhost`.

Each later request passes `require_session` (`server/auth/middleware.py`): `resolve` refuses a session idle 14 days or older than 30, otherwise slides `expires_at`. The middleware puts `user_config(base, user)` on `request.state.cfg`; `get_cfg` and `get_db` (`server/api/deps.py`) give routes that account's folder and a `Db` scoped to it. `Db` refuses an empty user id; only `Db.system` (auth, migrations, account listing) sees no account. CLI commands take `--user USERNAME` (needed once there are several accounts); `ka users list` and `ka users reset-password USERNAME` are for the operator.

## In the UI

`/welcome`, `/signup` and `/login` sit behind `SignedOut` (signed-in people go to `/chat`); everything else sits behind `Shell` (see [shell and sidebar](shell-and-sidebar.md)) (signed-out people go to `/welcome`). Sign-up and sign-in share `AuthFrame.tsx`, the app's own header and screen frame, and each links to the other. On phones the buttons sit at the bottom inside the safe area, inputs are 16px so iOS does not zoom, and `autocomplete` lets the Keychain save and fill the password. The fields are core `Field`s and `Input`s; the submit is a core `Button` that shows "One moment…" with the ring while the request runs, and a failure shows as an error `Notice`; the welcome buttons are `ButtonLink`s. Rules (`min_password`, `username_rule`) come from `/api/auth/status`.  After sign-in or sign-up the query cache is cleared. A 401 calls `onUnauthorized` (`session.ts`): the path and unsent text are saved with the username and given back only to that same account after it signs in.

## More

- [Shell and sidebar](shell-and-sidebar.md): the signed-in frame, drawer and Pending bell.
- [Sessions, limits and failure cases](sessions-and-limits.md): why sessions are server-side, rate limits, sign-up closing, the failure table.

Source: `ui/src/features/auth/*`, `ui/src/app/Shell.tsx`, `ui/src/app/routes.tsx`, `server/auth/*`, `server/api/auth.py`, `server/api/deps.py`, `server/users.py`, `server/cli.py`
