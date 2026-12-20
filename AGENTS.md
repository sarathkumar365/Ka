# Ka coding rules

Read `context/index.md` first, then only the files it points to for your task.
Never load any `*.interview.md` file (keeps context lean).

## Commands
- `uv sync` install
- `uv run pytest` tests
- `uv run ruff check .` lint
- `uv run ka [--user USERNAME] check|import|statements` CLI (`--user` needed once there are several accounts; `check` without it checks every account); `uv run ka users list|reset-password USERNAME`
- `uv run ka google login|status|probe`, `uv run ka sheet push` (flag `google`)
- `uv run ka chat [--local] [--resume ID]` terminal chat; `uv run ka pending [approve|reject ID]`; `uv run ka extract [--date YYYY-MM-DD] [--local] [--log]`
- `uv run ka loops [list|pause|resume|run ID]` scheduled tasks
- `uv run ka suggest` queue category suggestions for uncategorised rows
- `uv run ka intake FILE... [--memory F --source NAME]...` resume and memory exports to pending cards; `uv run ka serve [--port N] [--mode vendor|local_first|local_only]` web UI on 127.0.0.1:8000 (`--mode` needs flag `local_models`); `cd ui && npm install`, `npm run dev` (proxy to :8000), `npx vitest run`, `npm run lint` (oxlint), `npm run build`

## Ka rules
- No LLM call in the parser or tagging path.
- Money is `Decimal`, never `float`. Stored amounts are signed (negative = money out).
- Before editing, list the files and callers affected.
- No personal data, real statements, `.env` or secrets in this repo. The commit hook (`scripts/commit_guard.py`) enforces it; never edit the denylist to get past it.
- Personal data lives in the private data repo at the path in `config.yaml`.

## Structure
- Organise by feature, same name everywhere where possible: `server/api/<feature>.py` maps to `context/flows/<feature>`. Some differ (`api/auth.py` is `login`; `onboarding`, `conversations`, `approvals`, `describe` belong to other flows); `context/index.md` is the map.
- UI: build screens from `ui/src/core/` (rules: `context/design/index.md`). A missing piece is added to core, never styled inside a page. Any change to core updates `context/design/components.html` in the same commit; `ui/src/core/sheet.test.ts` checks it. When `ui/src/core/` or the sheet changes, run `uv run python scripts/ui_shots.py` and commit the new screenshots with the change. `context/design/components.html` shows every core component; it opens from disk in any browser. Point the owner to it when a UI look is discussed or changed.
- Core logic: `server/agent`, `server/auth`, `server/finance`, `server/intake`, `server/loops`, `server/memory`, `server/integrations`, `server/store`, `server/toolkits`, `server/web`. Tests mirror `server/`.

## Feature flags
- Every in-progress feature goes behind a flag in `config.yaml`, default off. Remove the flag when stable.

## Docs
- When a flow changes, update its `context/flows/` doc in the same commit (use the `flow-docs` skill).
- Tests: keep them few. One test per risky behaviour (money, parsing, guard, store), not per function.

## Issues
- `context/issues/tracker.md` tracks every known issue, with evidence, bucket and status. Read it before working on agent behaviour, memory, tools or routing.
- Found an issue? Add it there (next free `KA-NNN`, one bucket, evidence by conversation and message id, no personal data).
- Fixed one? Set its status to `fixed` with the commit hash in the same commit. `verified` only after it is checked in real use.
