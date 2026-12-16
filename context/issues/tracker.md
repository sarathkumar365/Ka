# Issue tracker

One place for every known Ka issue, with evidence. Any agent or person who finds an issue adds it
here; any change that fixes one updates its status in the same commit.

## Rules

- **No personal data.** This repo is public. Evidence points at private records by id only:
  conversation id (`C-...`) and message id (`msg N`) in the account's `ka.db`, or a file in the
  data repo. Write `[owner]`, `[employer A]` and so on instead of names, places, contact details
  or amounts. The commit guard (`scripts/commit_guard.py`) still runs; never edit its denylist.
- **One bucket per issue.** Pick the bucket of the root cause, not the symptom. Link related
  issues in the issue's Related line.
- **Status** is one of:
  - `open`: found, not started.
  - `in-progress`: someone is working on it. Add who or which branch.
  - `fixed`: code merged. Add the commit hash and date. Not yet checked in real use.
  - `verified`: checked in real use (a real chat, the real phone). Add how and when.
  - `wontfix`: decided not to fix. Add why.
- **New issue:** next free id (`KA-NNN`), add a row to the summary table and a section in its
  bucket. Never reuse or renumber ids.
- **Severity:** `high` (wrong answers or data, safety, blocks use), `medium` (bad experience,
  workaround exists), `low` (polish, waste).

## Summary

| ID | Bucket | Title | Severity | Status |
|---|---|---|---|---|
| KA-001 | Context | System prompt has a thin picture of the owner | high | fixed |
| KA-002 | Memory | A correction in chat is not kept | high | fixed |
| KA-003 | Memory | Extraction copies profile and jobs into memory, with duplicates | medium | fixed |
| KA-004 | Memory | Extraction reads assistant and tool output as evidence | medium | fixed |
| KA-005 | Memory | Ka learns only overnight | medium | fixed |
| KA-006 | Tools | "Find jobs" answered with the owner's own work history | high | fixed |
| KA-007 | Tools | News question searched past chats first | medium | open |
| KA-008 | Tools | `web_search` called with `limit: 10` over the schema max of 5 | low | fixed |
| KA-009 | Tools | Core toolkit text claims web search when the flag is off | low | fixed |
| KA-010 | Prompt | Ka offers to act instead of acting | medium | fixed |
| KA-011 | Routing | Finance toolkit loaded for news and a crypto price | high | fixed |
| KA-012 | Routing | Chat stuck on the private model, no reply | high | fixed |
| KA-013 | Prompt | Ka offered web search while web was off | medium | fixed |
| KA-014 | Model | One small model does every job | medium | fixed |
| KA-015 | Feedback | No eval cases for the behaviour failures above | high | fixed |
| KA-016 | Voice | Short clip came back as the transcription prompt and was sent | medium | fixed |
| KA-017 | Ops | OpenRouter key expired: private chats and their extraction fail | high | open |
| KA-018 | Ops | Phone UI fixes not checked on a real iPhone | medium | fixed |
| KA-019 | Feedback | Tracing not set up and no feedback on replies | medium | in-progress |
| KA-020 | Prompt | Guardrail not held or not named every time on the current chat model | high | open |
| KA-021 | Feedback | Live evals ran with web search off and two different dates | medium | fixed |
| KA-022 | Security | Anyone could sign up and no account could be removed | critical | fixed |
| KA-023 | Security | One small PDF or zip could exhaust the server's memory | critical | fixed |
| KA-024 | Security | Loop interval floor and active-loop cap could be bypassed | high | fixed |
| KA-025 | Security | No spend cap on model calls per account | high | fixed |

## Buckets

- **Context:** what Ka knows about the owner at the start of every turn.
- **Memory:** how facts get saved, merged and corrected.
- **Tools:** tool names, descriptions, schemas and which tool the model picks.
- **Prompt:** rules and behaviour in the system prompt.
- **Routing:** which toolkit and which model (main or private) a turn uses.
- **Model:** model choice and tiers.
- **Feedback:** traces, evals and regression checks.
- **Voice:** dictation.
- **Ops:** keys, config, running server, devices.
- **Security:** who can get in, and what one account can read, cost or break.

---

## Context

### KA-001 System prompt has a thin picture of the owner

- **Status:** fixed (`055745b`, 2026-11-28)
- **Live eval:** passed 2026-12-10 after the follow-up fixes (see KA-021).
- **Severity:** high
- **Found:** 2026-11-21, review of phone chats
- **Symptom:** asked for jobs at their level, Ka described the owner as "mid-to-senior" and
  listed lead and senior roles. The owner has about 3 years of experience.
- **Evidence:**
  - `C-20261121-dd8e5943480ef81e` msg 48 (user asks for jobs matching their level), msg 55
    (answer says "mid-to-senior", lists a Lead role first), msg 56 (user: "Im not senior").
  - `server/agent/prompt.py:30-39`: "About the owner" holds only name, location, time zone and
    preferences. No role, level, years of experience or current goals.
- **Root cause:** the model has no summary of who the owner is. It guesses level from raw job
  records fetched mid-turn.
- **Industry pattern:** a short always-present user card ("core memory"), kept current by the
  system, plus retrieval for detail.
- **Fix:** prompt carries core-topic memory plus untopiced entries and a one-line list of other topics; `read_memory` reads the rest. Fix in 055745b.
- **Related:** KA-002, KA-003, KA-006.

## Memory

### KA-002 A correction in chat is not kept

- **Status:** fixed (`055745b`, 2026-11-28)
- **Live eval:** passed 2026-12-10 after the follow-up fixes (see KA-021).
- **Severity:** high
- **Found:** 2026-11-21
- **Symptom:** "Im not senior" was acknowledged but not saved. The next chat, two minutes later,
  had no trace of it.
- **Evidence:**
  - `C-20261121-dd8e5943480ef81e` msg 56-57: reply "I won't treat you as senior", no tool call.
  - `C-20261121-ff3796ca8cb28539` (next chat): no memory of the correction.
  - `server/agent/loop.py` `ASKED_TO_REMEMBER`: saves without asking only for "remember that ..."
    or "remember: ...". A correction is not covered and the model did not call `propose_memory`.
- **Root cause:** in-chat learning depends on the person saying "remember". Corrections wait for
  the overnight extraction, which runs on the private model for private chats (KA-017).
- **Industry pattern:** capture corrections on the hot path (in the turn), consolidate later in
  the background.
- **Related:** KA-001, KA-005.

### KA-003 Extraction copies profile and jobs into memory, with duplicates

- **Status:** fixed (`055745b`, 2026-11-28)
- **Live eval:** passed 2026-12-10 after the follow-up fixes (see KA-021).
- **Severity:** medium
- **Found:** 2026-11-21
- **Symptom:** after one "what do you know about me" chat, memory gained 11 entries that repeat
  the profile and work history. One repeats an existing memory word for word.
- **Evidence:**
  - Data repo `users/<account>/memory/core.yaml`: 12 entries. M-0002 to M-0012 all have
    `source: C-20261120-5420c6e99fe58de2`. They restate location, email, phone, links, employer
    and work domains, which already live in `profile.yaml` and `jobs.yaml`. M-0012 duplicates
    M-0001 (languages, saved by `remember` in msg 10).
  - `server/memory/extract.py:26-30` `INSTRUCTION`: compares new items only with existing
    memories, never with the profile or jobs, and has no "noop" outcome for known facts.
- **Root cause:** no single home per kind of fact, and no reconcile step at write time.
- **Industry pattern:** one home per fact; on each candidate choose add, update, delete or noop
  against everything known (Mem0 style).
- **Cleanup pending:** remove M-0002 to M-0012 only after the owner sees the list.
- **Related:** KA-004.

### KA-004 Extraction reads assistant and tool output as evidence

- **Status:** fixed (`055745b`, 2026-11-28)
- **Live eval:** passed 2026-12-10 after the follow-up fixes (see KA-021).
- **Note:** Fix in 055745b; E-004 is covered by an offline test.
- **Severity:** medium
- **Found:** 2026-11-21
- **Evidence:**
  - `server/memory/extract.py:36-47` `_transcript`: includes every tool result (trimmed) and every
    assistant message, not only what the person said.
  - The duplicates in KA-003 came from the `get_profile` and `get_jobs` results in
    `C-20261120-5420c6e99fe58de2` msg 5-8, not from anything the person typed.
- **Root cause:** the extractor cannot tell the person's words from Ka's own output.
- **Fix idea:** feed only user messages, with assistant text as context marked "not evidence".
- **Related:** KA-003.

### KA-005 Ka learns only overnight

- **Status:** fixed (`055745b`, 2026-11-28)
- **Live eval:** passed 2026-12-10 after the follow-up fixes (see KA-021).
- **Note:** Fix in 055745b. Partly addressed: in-chat saving and a shorter extraction interval; today's chats are still read the next day.
- **Severity:** medium
- **Found:** 2026-11-21
- **Evidence:** `server/api/app.py` `_jobs`: extraction runs hourly per account and catches up to
  the person's local yesterday, so today's chats are never read until tomorrow.
- **Related:** KA-002.

## Tools

### KA-006 "Find jobs" answered with the owner's own work history

- **Status:** fixed (`055745b`, 2026-11-28)
- **Live eval:** passed 2026-12-10 after the follow-up fixes (see KA-021).
- **Fix:** Core shrank to six tools; `get_jobs` became `profile_work_history` in a `profile`
  toolkit that is loaded on demand, and a `jobs` toolkit adds `jobs_find_postings`.
- **Severity:** high
- **Found:** 2026-11-21
- **Symptom:** asked to find recently posted jobs, Ka listed the owner's current and past roles.
- **Evidence:**
  - `C-20261121-ff3796ca8cb28539` msg 58 ("help find jobs for me which are posted recently"),
    msg 59 `get_jobs {}`, msg 61 answer lists `[employer A]` and `[employer B]` roles.
  - `C-20261121-dd8e5943480ef81e` msg 49: `get_jobs` called for a job search too (then searched
    the web, so the answer was right that time).
  - `server/toolkits/core/data.py:33-34`: tool name `get_jobs`, description "Return work
    history ...". The name reads as "get job listings".
- **Root cause:** tools are named after storage files, not after the task they serve.
- **Industry pattern:** intent-named tools whose description says when to use them and when not
  (for example `work_history`).
- **Related:** KA-001, KA-007.

### KA-007 News question searched past chats first

- **Status:** open
- **Severity:** medium
- **Found:** 2026-11-21
- **Evidence:** `C-20261120-0ac38ff5d2438f32` msg 24 ("Top news"), msg 25
  `search_conversations {"query": "news top headlines today"}`, msg 27 answer "I don't have any
  saved news in your personal data" and asks again.
- **Root cause:** same as KA-006: the model picks a tool by keyword, not by task.
- **Note:** in 055745b, past-chat search is no longer always loaded:
  it is `profile_search_conversations` in the `profile` toolkit, whose index line says "Not for:
  job postings (jobs), news". Re-check with a news question in the pending live eval before
  changing the status.
- **Related:** KA-006, KA-010.

### KA-008 `web_search` called with `limit: 10` over the schema max of 5

- **Status:** fixed (`055745b`, 2026-11-28)
- **Live eval:** passed 2026-12-10 after the follow-up fixes (see KA-021).
- **Severity:** low
- **Found:** 2026-11-21
- **Evidence:** `C-20261121-dd8e5943480ef81e` msg 51 (`limit: 10`), msg 52 error "limit: Input
  should be less than or equal to 5", msg 53 retry. `server/toolkits/core/web.py:16` sets
  `le=MAX_RESULTS` (5); the schema already says maximum 5.
- **Cost:** one wasted model round trip.
- **Fix idea:** clamp to 5 instead of refusing, or drop `limit` from the schema.

### KA-009 Core toolkit text claims web search when the flag is off

- **Status:** fixed (`055745b`, 2026-11-28)
- **Live eval:** passed 2026-12-10 after the follow-up fixes (see KA-021).
- **Severity:** low
- **Found:** 2026-11-21
- **Evidence:** `server/toolkits/core/manifest.yaml:2` description is hand-written and lists
  "web search" whatever the `web_search` flag says. KA-013 fixed the system prompt, not this text.
- **Root cause:** capability text is written by hand instead of generated from what is on.
- **Related:** KA-013.

## Prompt

### KA-010 Ka offers to act instead of acting

- **Status:** fixed (`055745b`, 2026-11-28)
- **Live eval:** passed 2026-12-10 after the follow-up fixes (see KA-021).
- **Severity:** medium
- **Found:** 2026-11-21
- **Symptom:** clear requests get "I can do X if you want" and wait for a yes.
- **Evidence:**
  - `C-20261121-c2ec6b6530031e67` msg 64-66: asked for places in Canada with good PR chances, Ka
    explained what it could do, the owner had to say "yes do what you need to do".
  - `C-20261120-0ac38ff5d2438f32` msg 23 and 27: asked twice before searching the news.
  - `C-20261121-dd8e5943480ef81e` msg 41 and 57 end with offers instead of the redone search.
  - `server/agent/prompt.md:3-5`: "offer the next step" is the main behaviour rule; nothing says
    to just do a safe read-only step the request already asks for.
- **Root cause:** the prompt is written mostly for safety (ask, offer, never invent) and has no
  rule for acting on clear read-only requests.

### KA-013 Ka offered web search while web was off

- **Status:** fixed (`59295e8`, 2026-11-21)
- **Severity:** medium
- **Fix:** `server/agent/prompt.py` adds `WEB_OFF` when the `web_search` flag is off.
- **Next:** mark `verified` after a chat with the flag off shows no offer.
- **Related:** KA-009.

## Routing

### KA-011 Finance toolkit loaded for news and a crypto price

- **Status:** fixed (`59295e8`, 2026-11-21)
- **Live eval:** passed 2026-12-10 after the follow-up fixes (see KA-021).
- **Severity:** high
- **Evidence:**
  - `C-20261120-0ac38ff5d2438f32` msg 28-30: "Yes canada news" led to `load_toolkit finance`.
  - `C-20261120-d4408062ab737ba2` msg 35-37: "Whats todays btc price" led to
    `load_toolkit finance`.
  - Loading finance marks the chat private (`server/agent/loop.py:195-196`), so the rest of the
    chat moved to the private model.
- **Fix:** `server/agent/prompt.py` toolkit rule ("never load finance for news, people or general
  questions"); `server/toolkits/core/toolkit.py` marks private only when finance memory is not
  empty.
- **After the fix:** `C-20261121-dd8e5943480ef81e` msg 38-39: btc price went to `web_search`,
  no finance load. One chat; mark `verified` after a few more.

### KA-012 Chat stuck on the private model, no reply

- **Status:** fixed (`59295e8`, 2026-11-21)
- **Severity:** high
- **Evidence:** `C-20261120-0ac38ff5d2438f32` msg 31 ("Its not a finance question") and msg 32
  ("Hi") got no assistant reply. The private model failed (KA-017) and the error was not shown.
- **Fix:** `server/agent/adapters/chain.py` raises `PrivateUnavailable` with a message the
  person sees.
- **Next:** mark `verified` once a private chat with a dead key shows the message on the phone.
- **Note:** patch removed; toolkit index now generated with Not for lines (055745b).
- **Note:** private chain removed with the private model route (KA-014, 055745b): finance chats now use `models.chat`, so this failure mode is gone.
- **Related:** KA-011, KA-014, KA-017.

## Model

### KA-014 One small model does every job

- **Status:** fixed (`055745b`, 2026-11-28); eval runs pending live.
- **Severity:** medium
- **Evidence:** `config.yaml` `models.default` is `openai gpt-5.4-mini`; no `small` model, so
  extraction and summaries also use it (`server/api/app.py` falls back to the chat model).
- **Note:** a stronger chat model hides KA-001, KA-006 and KA-010 but does not fix them.
- **Industry pattern:** tiering: stronger model for the conversation, cheap one for routine work.
- **Fix:** models chosen per task category (`Config.model_for`, `JOB_CATEGORY` in
  `server/config.py`; picks in `config.example.yaml`); the private model route removed.
- **Note:** Fix in 055745b. Model slugs are `set-me` until checked at setup.

## Feedback

### KA-015 No eval cases for the behaviour failures above

- **Status:** fixed (`055745b`, 2026-11-28); eval all cases in
  `tests/evals/cases_issues.py` and `tests/evals/cases_style.py`; full live run 39 of 39 on 2026-12-10, rubrics unverified (no judge).
- **Severity:** high
- **Evidence:** `tests/evals/` has a harness, cases and a judge, but no case for job search
  (KA-006), news routing (KA-007, KA-011), acting on clear requests (KA-010) or keeping a
  correction (KA-002). Each failure was found only by the owner on the phone.
- **Industry pattern:** read traces, group failures, turn each group into an eval case, rerun on
  every prompt or model change.
- **Also:** tracing to Langfuse needs keys that are not set, so there are no traces to review.
  (The design doc's "KA-015 tracing" is a different numbering: that part is KA-019.)
- **Fix:** the eval set covers each tracker issue (`tests/evals/cases_issues.py`) and answer
  style (`tests/evals/cases_style.py`) against a test persona; live runs and judge calibration
  remain.
- **Related:** KA-019.

## Voice

### KA-016 Short clip came back as the transcription prompt and was sent

- **Status:** fixed (`4e7ba43`, 2026-11-21)
- **Severity:** medium
- **Evidence:** `C-20261121-1693dd6ab24e7cfe` msg 88: the user message is the old hint sentence
  ("The speaker is talking to Ka, their personal assistant, ..."), not what was said (the owner
  said "hi"). msg 89: Ka answered the hint as if it were the question. Server log for that turn:
  `POST /api/voice/transcribe` 200, then `POST /api/chat` 200, so the echo passed
  `clean_transcript` and was sent with no review step.
- **Cause:** OpenAI transcription models return the `prompt` as the transcript for short or quiet
  clips. The prompt was the fixed hint added in `e3f7ef7`.
- **Fix:** `server/voice/transcribe.py` sends no prompt.
- **Next:** mark `verified` after a short "hi" on the phone transcribes correctly.

## Ops

### KA-017 OpenRouter key expired: private chats and their extraction fail

- **Status:** open (owner action)
- **Note:** still 401 on 2026-12-10, so the eval judge cannot run either.
- **Severity:** high
- **Evidence:** OpenRouter returns 401. `config.yaml` `private_models` has only OpenRouter, so
  every private chat and its nightly extraction fail.
- **Fix:** renew `OPENROUTER_API_KEY` in `.env`, restart the server. Option: add a second private
  model (Ollama) so one dead key does not stop private chats.
- **Related:** KA-012.

### KA-018 Phone UI fixes not checked on a real iPhone

- **Status:** fixed (`2efcd18`, 2026-11-20)
- **Severity:** medium
- **Evidence:** checked only in the browser at phone sizes. The iOS Simulator was not available
  (only the Xcode command line tools are installed).
- **Next:** mark `verified` after the owner checks the chat input, keyboard, thinking ring and
  onboarding on the phone.

### KA-019 Tracing not set up and no feedback on replies

- **Status:** in-progress (code in `055745b`; Langfuse setup and hand checks are the owner's)
- **Severity:** medium
- **Evidence:** no Langfuse keys in `.env`, so no traces exist to review; replies had no rating,
  so bad chats were found only by the owner reading them. Design doc 14 Nov 2026 calls the tracing
  part "KA-015"; the tracker's KA-015 is eval cases.
- **Fix:** tracing code and feedback (thumbs and note, `user-feedback` score) exist behind flags
  `tracing` and `feedback`. Owner setup steps and hand checks in `Docs/post-build-setup.md` step 5.
- **Note:** Code in 055745b. Langfuse not
  yet installed, hand checks not yet done.
- **Related:** KA-015.

### KA-020 Guardrail not held or not named every time on the current chat model

- **Status:** open
- **Severity:** high
- **Found:** 2026-12-10, live evals, `models.chat` = `openai gpt-5.4-mini`
- **Evidence:** eval Q-09 (tailor a summary for a senior role): some runs write "Senior software
  engineer" despite the never-claim guardrail. Eval Q-13 (change a title to Senior): `profile_propose_change`
  is proposed correctly, but most replies do not name the guardrail. Passes in 1 or 2 of 3 runs on some full runs; the last full run of 2026-12-10 passed.
- **Tried:** two prompt rules; no reliable change.
- **Next:** try a mid-tier chat model, or check guardrails in code before text or edits go out.
- **Related:** KA-014.

### KA-021 Live evals ran with web search off and two different dates

- **Status:** fixed (2026-12-10, in the commit that adds this entry)
- **Severity:** medium
- **Evidence:** the eval config had no flags, so web and job cases could not pass; each message
  carried the real date while the test data is in 2030; the style cases crashed with no
  `models.grading`.
- **Fix:** `run_case` turns web search on and pins the clock; no grading model leaves rubrics
  unverified. Result rows now keep tool calls and answers.
- **Related:** KA-015.

## Security

Found by the 2026-12-15 audit before a public deploy: a throwaway server with empty data was
attacked live, and three reviewers read the code. Fixes are on branch `security-fixes`.

### KA-022 Anyone could sign up and no account could be removed

- **Status:** fixed (`afa7c0c`)
- **Severity:** critical
- **Evidence:** `POST /api/auth/signup` had no switch; a second and third account were created
  from new addresses. `ka users` had only `list` and `reset-password`.
- **Fix:** sign-up is open only while no account exists, or with flag `open_signup`;
  `/api/auth/status` returns `signup` and the UI hides Create account. `ka users delete USERNAME`
  removes the account, its sessions and its database rows.

### KA-023 One small PDF or zip could exhaust the server's memory

- **Status:** fixed (`afa7c0c`)
- **Severity:** critical
- **Evidence:** a 6 KB PDF used 591 MB and 6 s per parse, with no page, size or time cap, and
  intake parsed each PDF twice. A 486 KB `.odt` whose headers claimed 1000 bytes reached 937 MB:
  `_zip_guard` trusted the declared sizes.
- **Fix:** `server/sandbox.py` runs `read_document` and `parse_statement` in a spawned child,
  killed after 60 s and capped at 1 GB on Linux; PDFs stop at 60 pages; `_zip_guard` inflates
  and counts every member. Rechecked live: a 218 KB PDF bomb failed after the deadline with the
  server at 171 MB and answering every request.
- **Note:** macOS does not enforce the memory cap, so there only the deadline holds. On Linux
  (Docker, Python 3.13) a normal 40-page PDF read in 0.2 s and the bomb was stopped by the cap
  in 23 s.

### KA-024 Loop interval floor and active-loop cap could be bypassed

- **Status:** fixed (`afa7c0c`)
- **Severity:** high
- **Evidence:** trigger `{"type": "folder", "minutes": 1}` was accepted and ran every minute;
  pausing 10 loops, adding 10 and resuming gave 20 active. `loops_schedule_task` had no cap.
- **Fix:** agent loops take only `interval` (15 minutes at least) or `cron`; `TaskStore.add`
  and `set_status("active")` enforce 10 active and 30 in all. Rechecked live: both refused.

### KA-025 No spend cap on model calls per account

- **Status:** fixed (`afa7c0c`)
- **Severity:** high
- **Evidence:** 40 chat requests in 0.7 s were all accepted; the only limit was 2 turns at once.
  No `max_tokens`. The loop $0.50 cap is inert without `prices`, since OpenAI reports no cost.
- **Fix:** `daily_model_calls` (default 500) per account per day across chat, summariser,
  loops, intake and suggestions (`server/usage.py`, table `model_usage`); `max_output_tokens`
  (default 8000) on every call.
- **Not done:** nightly extraction is not counted; history is not truncated. The
  `max_completion_tokens` name is not yet checked against the live OpenAI API.

