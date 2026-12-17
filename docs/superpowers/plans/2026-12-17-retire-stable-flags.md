# Retire Stable Flags Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nine stable features lose their flags and are always on; the empty chat says "Hello world".

**Architecture:** The nine names move from `FLAGS` to `REMOVED_FLAGS`, so a stale config line refuses to load. Every `is_on` / `require_flag` / `flag=` gate on them is deleted, leaving the "on" path. The UI drops its `settings.flags.*` checks; the mic is shown from a new `voice_ready` in `/api/settings`.

**Tech Stack:** Python 3 / FastAPI / pytest; React + TypeScript / vitest.

**Spec:** `docs/superpowers/specs/2026-12-17-retire-stable-flags-design.md`

## Global Constraints

- Retired names: `web_ui`, `intake`, `nightly_extraction`, `category_suggestions`, `loops`, `voice`, `voice_wave`, `feedback`, `attachments`.
- `REMOVED_FLAGS` message for each: `removed on 17 Dec, always on; delete it from flags`.
- Flags that stay: `google`, `tracing`, `web_search`, `movies`, `local_models`, `open_signup`.
- Headline copy, exact: `Hello world`.
- `/api/settings` key: `voice_ready` (bool, true when `OPENAI_API_KEY` is set and non-empty).
- Flow docs change in the same commit as their code (`flow-docs` skill). Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Work on branch `retire-stable-flags` in a worktree; merge only on the owner's OK.

## Review Focus

1. Owner's `config.yaml` still names a retired flag after the merge: Ka must not be restarted before the nine lines are deleted (Task 3 does both, in that order).
2. Google on and loops paused: the Drive folder is no longer synced by the old job; the statement loop owns it, and pausing loops pauses that too. Expected and documented, not a bug.
3. `OPENAI_API_KEY` missing: no mic in the composer, no error toast (Task 2 test).
4. A test or eval case still passing `flags={"attachments": True}` etc.: config load must fail loudly, so none may remain (Task 1 grep step).
5. Onboarding with an empty data repo: the "Set up Ka" state shows (was hidden only by `intake` off).

---

### Task 1: Server — retire the nine flags

**Files:**
- Modify: `server/flags.py` (FLAGS, REMOVED_FLAGS)
- Modify, delete the gate and keep the "on" path: `server/cli.py` (lines ~106, 141, 245, 283, 336, 444), `server/api/intake.py:_on`, `server/api/onboarding.py:status`, `server/api/pending.py:after_import`, `server/api/chat.py` (attachments check), `server/api/voice.py`, `server/api/attachments.py`, `server/api/feedback.py`, `server/api/loops.py` (router dependencies), `server/api/app.py` (`run_loops`, nightly jobs, drive_sync job and its `drive_job` import), `server/loops/triggers.py:sync`, `server/loops/service.py`, `server/loops/runner.py:run_task` (drop `loops_on`), `server/toolkits/core/files.py` (two `flag="attachments"`), `server/toolkits/loops/tools.py` (`flag="loops"`), `server/toolkits/loops/manifest.yaml` (`flag: loops`)
- Modify: `server/api/settings.py` (add `voice_ready`)
- Modify: `server/finance/drive_inbox.py` — delete `drive_job` only if no caller remains after app.py changes (`grep -rn drive_job server`)
- Modify: `config.example.yaml` (delete the nine lines)
- Tests: `tests/api/test_flags.py`, and the files listed in Step 5
- Docs: `context/flows/flags.md`, plus each flow doc that says "flag X" for a retired name (`grep -rln` in Step 7)

**Interfaces:**
- Produces: `GET /api/settings` → `flags` and `flag_info` hold only the six remaining names; new top-level `voice_ready: bool`.
- Produces: `run_task(task, db, body, now, prices=...)` without `loops_on`.

- [ ] **Step 1: Write the failing tests** in `tests/api/test_flags.py`

```python
RETIRED = ["web_ui", "intake", "nightly_extraction", "category_suggestions", "loops",
           "voice", "voice_wave", "feedback", "attachments"]

@pytest.mark.parametrize("name", RETIRED)
def test_retired_flag_in_config_refuses_to_load(tmp_path, name):
    path = tmp_path / "c.yaml"
    path.write_text(f"data_repo: /x\nflags: {{{name}: true}}\n")
    with pytest.raises(ConfigError, match=f"flag {name}: removed on 17 Dec"):
        load_config(path)

def test_stable_features_need_no_flag(make_client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    c = make_client()  # config with no flags at all
    s = c.get("/api/settings").json()
    assert set(s["flags"]) == {"google", "tracing", "web_search", "movies", "local_models", "open_signup"}
    assert s["voice_ready"] is False
    assert c.get("/api/loops").status_code == 200
    assert c.post("/api/feedback", json={"message_id": 999999, "rating": "up"}).status_code == 404  # route exists: unknown message, not hidden route
```

Adjust the loops path to the router's real list route if it differs (`grep -n '@router.get' server/api/loops.py`). The feedback assertion must hit the handler's own 404 ("no such message"), not the flag gate: check the response detail text.

- [ ] **Step 2: Run to verify they fail**

Run: `uv run pytest tests/api/test_flags.py -q`
Expected: FAIL (configs load; settings lists 15 flags; no `voice_ready`).

- [ ] **Step 3: Implement**

Move the nine to `REMOVED_FLAGS` with the exact message; delete every gate listed under Files, keeping the code the gate protected. `voice_ready = bool(os.environ.get("OPENAI_API_KEY"))`. In `test_is_on_defaults_off_and_rejects_typos` swap `"loops"` for `"movies"`.

- [ ] **Step 4: Run the new tests**

Run: `uv run pytest tests/api/test_flags.py -q`
Expected: PASS.

- [ ] **Step 5: Fix the rest of the suite**

Delete tests that only check an off path: `test_loops_404_when_flag_off`, feedback `test_route_is_hidden_while_flag_off`, `test_intake_off_returns_404`, attachments `test_routes_hidden_while_flag_off`, `test_flag_off_never_needs_onboarding`, voice `test_route_is_hidden_while_flag_off`, files `test_tools_hidden_while_flag_off`, and any test of `run_task(loops_on=False)` or the old drive_sync job. Remove `flags={...}` / `model_copy(update={"flags": ...})` overrides that name a retired flag (tests/test_tracing.py, test_attachments, test_onboarding, test_config, test_feedback, test_scheduler, test_loops, test_agent_task, test_intake, test_files, test_statement_loop, test_voice, evals/cases_attachments.py). `test_config.py` uses `movies: false` instead of `loops: false`.

Run: `grep -rnE '"(web_ui|intake|nightly_extraction|category_suggestions|loops|voice|voice_wave|feedback|attachments)"\s*:\s*(True|False)|\b(web_ui|nightly_extraction|category_suggestions|voice_wave|feedback|attachments|intake|voice|loops):\s*(true|false)' tests server config.example.yaml`
Expected: no output.

- [ ] **Step 6: Full suite and lint**

Run: `uv run pytest -q && uv run ruff check .`
Expected: all pass (≈517 minus the deleted off-path tests, plus 10 new), ruff clean.

- [ ] **Step 7: Docs**

`context/flows/flags.md`: remove the nine from the gate table and worked example, add a line on the 17 Dec retirement. Then `grep -rlnE 'flag `?(web_ui|intake|nightly_extraction|category_suggestions|loops|voice|voice_wave|feedback|attachments)\b' context --include=*.md | grep -v interview` and reword each hit to describe the feature as always on (loops: the stop switch is the off switch; Drive folder is owned by the statement loop). Update `AGENTS.md` command notes that say "(flag X)" for a retired name.

- [ ] **Step 8: Commit**

`git commit -m "refactor(flags): retire nine stable flags; features always on"` (all of the above, docs included).

### Task 2: UI — drop flag checks, mic from voice_ready, new headline

**Files:**
- Modify: `ui/src/lib/api.ts` (Settings type: `voice_ready: boolean`)
- Modify: `ui/src/features/chat/ChatPage.tsx` (lines ~72–75: `voiceOn = settings?.voice_ready === true`, wave always with voice, feedback and attachments always on; headline line ~351)
- Modify: `ui/src/app/Sidebar.tsx:48` (loops link always), `ui/src/features/settings/SettingsPage.tsx` (drop the nine from `FLAGS`; loops stop switch and intake section always shown)
- Test: `ui/src/features/chat/emptyState.test.ts` or a new `ui/src/features/chat/headline.test.tsx`
- Docs: `context/flows/chat/entity.md` or `chat/index.md` where the empty state's copy is described; `context/flows/voice/index.md` (mic shows when `voice_ready`)

**Interfaces:**
- Consumes: `voice_ready` from Task 1.
- Produces: `export const HEADLINE = 'Hello world'` in `ui/src/features/chat/emptyState.ts`, rendered by ChatPage in place of the old sentence.

- [ ] **Step 1: Write the failing test** in `ui/src/features/chat/emptyState.test.ts`

```ts
import { HEADLINE } from './emptyState'
test('the empty chat says hello', () => {
  expect(HEADLINE).toBe('Hello world')
})
```

- [ ] **Step 2: Run to verify it fails**

Run: `cd ui && npx vitest run src/features/chat/emptyState.test.ts`
Expected: FAIL (`HEADLINE` undefined).

- [ ] **Step 3: Implement** per the Files list.

- [ ] **Step 4: Checks**

Run: `cd ui && npx vitest run && npx tsc -b && npm run lint && npm run build`
Expected: all tests pass; tsc clean; lint warnings not above main's count (12); build ok.

- [ ] **Step 5: Browser check** on a throwaway server (scratchpad config with no `flags:` block, dummy keys): empty chat shows `Hello world`; mic visible with `OPENAI_API_KEY=dummy`, absent with it unset; Settings lists only the six flags; Loops link in the sidebar.

- [ ] **Step 6: Commit**

`git commit -m "feat(chat): Hello world headline; UI drops retired flag checks"`

### Task 3: Merge and owner config (after the owner's OK)

- [ ] **Step 1:** Ask the owner before merging (finishing-a-development-branch).
- [ ] **Step 2:** After merge: delete the nine lines from the owner's private `config.yaml` (gitignored; nothing committed), then `uv run python -c "from server.config import load_config; load_config()"` → no error.
- [ ] **Step 3:** Restart `ka.service` only if the owner asks; check `systemctl --user is-active ka.service` and the log for errors.
