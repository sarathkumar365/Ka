# Context index

| File | Covers |
|---|---|
| `decisions.md` | Why each choice was made: redacted design spec plus dated addenda (steps 1-3, UI, intake, first-run, Google, categories, private routing, send-once, 22 Nov fixes) |
| `conventions.md` | Code style, testing, naming |
| `flows/` | One doc per core flow (see below) |
| `features.md` | Feature backlog: capabilities Ka lacks compared with a normal chat assistant (F-NNN), with status and design notes. Bugs stay in `issues/tracker.md` |
| `issues/tracker.md` | Every known issue: bucket, severity, evidence, status (`open`, `in-progress`, `fixed`, `verified`, `wontfix`). Every agent adds what it finds and updates status when it fixes one |

## Flows

| Flow | Doc | Source files |
|---|---|---|
| import-statement | `flows/import-statement.md` | `server/finance/{parser,reconcile,tagging,store,importer,suggest,models}.py`, `server/sandbox.py`, `server/cli.py` |
| web | `flows/web.md` | `server/web/*`, `server/toolkits/core/web.py`, `server/toolkits/jobs/*`, `server/agent/context.py` |
| loops | `flows/loops/index.md` (agent tasks and routes: `flows/loops/agent-tasks.md`; limits: `flows/loops/limits.md`) | `ui/src/features/loops/*`, `ui/src/features/pending/LoopCards.tsx`, `server/loops/*`, `server/api/loops.py`, `server/toolkits/loops/*`, `server/memory/pending.py`, `server/api/app.py`, `server/cli.py` |
| movies | `flows/movies.md` | `server/toolkits/movies/*`, `server/integrations/tmdb.py` |
| toolkits | `flows/toolkits.md` | `server/toolkits/*` (core, profile, jobs, loops, finance, movies), `server/agent/tools/registry.py`, `server/agent/turn.py`, `server/agent/core/*`, `server/api/describe.py` |
| tools | `flows/tools.md` | `server/toolkits/*/*.py`, `server/agent/tools/registry.py`, `server/finance/{queries,statements}.py`, `server/integrations/data_repo/writer.py` |
| agent core | `flows/agent-core/index.md` (worked example: `worked-example.md`; Ka harness: `harness.md`; streaming: `streaming.md`; failures: `failures.md`) | `server/agent/core/{loop,types}.py`, `server/agent/turn.py`, `tests/agent/core/*` |
| ask-question | `flows/ask-question.md` | `server/agent/{turn,prompt}.py`, `server/agent/core/*`, `server/usage.py`, `server/agent/prompt.md`, `server/agent/adapters/*.py`, `server/store/db.py`, `server/chat.py` |
| nightly-extraction | `flows/nightly-extraction/index.md` (worked example: `worked-example.md`; failures: `failures.md`) | `server/memory/extract.py`, `server/scheduler.py`, `server/cli.py`, `server/jobs.py`, `server/api/app.py` |
| review-pending | `flows/review-pending.md` | `server/memory/pending.py`, `server/toolkits/core/memory.py`, `server/cli.py` |
| evals | `flows/evals.md` | `tests/evals/*` |
| chat | `flows/chat/index.md` (entity and composer: `flows/chat/entity.md`; feedback: `flows/chat/feedback.md`; activity row, ring, code copy: `flows/chat/activity.md`; request options, edit, copy: `flows/chat/send-options.md`; streaming reply: `flows/chat/streaming.md`; private chats: `flows/chat/private.md`; failures: `flows/chat/failures.md`) | `server/api/{chat,approvals,describe,conversations,feedback}.py`, `server/agent/turn.py`, `ui/src/features/chat/*`, `ui/src/app/Sidebar.tsx`, `ui/src/lib/stream.ts`, `ui/src/lib/api.ts`, `ui/src/lib/strings.ts`, `ui/src/core/{Icon.tsx,Ring.tsx,ringPath.ts}`, `ui/src/lib/clipboard.ts` |
| pending (UI) | `flows/pending.md` | `server/api/pending.py`, `ui/src/features/pending/*` |
| google | `flows/google/index.md` (routes and failures: `routes-and-failures.md`) | `server/integrations/google/*`, `server/finance/{drive_inbox,sheet_copy}.py`, `server/api/google.py`, `server/google_settings.py`, `ui/src/features/settings/GoogleSection.tsx`, `ui/src/features/pending/StatementCard.tsx`, `server/jobs.py`, `server/api/app.py` |
| activity | `flows/activity.md` | `server/api/{activity,describe}.py`, `ui/src/features/activity/*` |
| settings | `flows/settings.md` | `server/api/settings.py`, `ui/src/features/settings/*`, `ui/src/lib/theme.ts` |
| pwa | `flows/pwa/index.md` (new machine and logs: `new-machine.md`) | `ui/vite.config.ts`, `ui/index.html`, `ui/src/lib/viewport.ts`, `ui/src/styles.css`, `ui/src/core/{tokens,base}.css`, `server/api/app.py`, `ui/src/main.tsx`, `ui/scripts/make-icons.mjs`, `scripts/setup.sh` |
| intake | `flows/intake/index.md` (Send step and memory: `send.md`; reading untrusted files: `safe-reading.md`; first run and failures: `first-run-and-failures.md`) | `server/intake/*`, `server/sandbox.py`, `server/api/{intake,onboarding}.py`, `ui/src/features/onboarding/*`, `ui/src/app/Shell.tsx` |
| data repo | `flows/data-repo.md` | `server/integrations/data_repo/{loader,writer}.py`, `server/integrations/data_repo/schemas/*`, `server/users.py`, `server/users_starter/*` |
| login | `flows/login/index.md` (shell and sidebar: `flows/login/shell-and-sidebar.md`; limits and failures: `flows/login/sessions-and-limits.md`) | `ui/src/features/auth/*`, `ui/src/app/{Shell,routes}.tsx`, `ui/src/app/{useWide.ts,newChat.ts,shell.css}`, `server/auth/*`, `server/api/{auth,deps}.py`, `server/users.py`, `server/locks.py`, `server/jobs.py`, `server/store/migrations.py` |
| tracing | `flows/tracing.md` | `server/tracing.py`, `server/agent/turn.py` |
| voice | `flows/voice/index.md` (worked example: `worked-example.md`; failures: `failures.md`) | `server/voice/*`, `server/api/voice.py`, `ui/src/features/voice/*`, `ui/src/features/chat/{Composer,ChatPage}.tsx`, `ui/src/features/chat/entityStyle.ts` |
| flags | `flows/flags.md` | `server/flags.py`, `server/api/settings.py` |
| config | `flows/config.md` | `server/config.py`, `server/env.py`, `server/usage.py`, `config.example.yaml`, `server/agent/{routing,local_detect}.py`, `server/agent/adapters/fallback.py` |
| models | `flows/models/index.md` (catalogue: `catalogue.md`; per-chat choice: `choice.md`; picker UI: `picker.md`; thinking send-back: `send-back.md`) | `ui/src/features/chat/{ModelPicker.tsx,modelChoice.ts,ChatPage.tsx}`, `ui/src/lib/{api,stream}.ts`, `server/integrations/openrouter_catalog.py`, `server/api/{models,chat,conversations,app}.py`, `server/store/{db,migrations}.py`, `server/agent/adapters/openai_compat.py`, `server/agent/core/types.py`, `server/agent/{turn,context,routing}.py`, `server/agent/tools/registry.py` (`ToolContext.catalog`), `server/attachments/expand.py` (`sees_images`), `server/tracing.py`, `server/cli.py` |
| attachments | `flows/attachments/index.md` (upload: `upload.md`; upload checks: `upload-checks.md`; composer: `composer.md`; model copy: `model.md`; failures: `failures.md`) | `ui/src/features/chat/{attachments.ts,AttachmentChips.tsx,Composer.tsx}`, `server/attachments/*`, `server/api/attachments.py`, `server/toolkits/core/files.py`, `server/intake/readers.py`, `server/store/{db,migrations}.py` (`attachments` table), `server/config.py` (`attachments_dir`) |
| design | `design/index.md` (UI rules; every core component: `design/core-components.md`; living sheet, opens from disk: `design/components.html`) | `ui/src/core/*`, `ui/src/styles.css` |
| commit guard | `flows/commit-guard.md` | `scripts/commit_guard.py`, `scripts/hooks/pre-commit` |
