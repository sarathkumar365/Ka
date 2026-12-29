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
| KA-013 | Prompt | Ka offered web search while web was off | medium | verified |
| KA-014 | Model | One small model does every job | medium | fixed |
| KA-015 | Feedback | No eval cases for the behaviour failures above | high | fixed |
| KA-016 | Voice | Short clip came back as the transcription prompt and was sent | medium | fixed |
| KA-017 | Ops | OpenRouter key expired: private chats and their extraction fail | high | fixed |
| KA-018 | Ops | Phone UI fixes not checked on a real iPhone | medium | fixed |
| KA-019 | Feedback | Tracing not set up and no feedback on replies | medium | in-progress |
| KA-020 | Prompt | Guardrail not held or not named every time on the current chat model | high | open |
| KA-021 | Feedback | Live evals ran with web search off and two different dates | medium | fixed |
| KA-022 | Ops | A fresh setup leaves web search off although the search keys are set | medium | open |
| KA-023 | Tools | `read_memory` called with an invented topic to look for a capability | low | open |
| KA-024 | Prompt | A missing capability is reported as a dead end, with no reason or way to turn it on | medium | open |
| KA-025 | Prompt | A memory rule is named to the owner as a guardrail, with its internal id | medium | open |
| KA-026 | Prompt | A "why" question gets the same surface answer four times, never the cause | high | open |
| KA-027 | Prompt | Ka offers to check instead of checking (KA-010 back on the current chat model) | medium | open |
| KA-028 | Memory | Imported memory rules and preferences apply to every reply, unscoped and unchecked | high | open |
| KA-029 | Prompt | Ka gives a test date that can likely no longer be booked, from a snippet, without opening the official page | high | open |
| KA-030 | Security | Anyone could sign up and no account could be removed | critical | fixed |
| KA-031 | Security | One small PDF or zip could exhaust the server's memory | critical | fixed |
| KA-032 | Security | Loop interval floor and active-loop cap could be bypassed | high | fixed |
| KA-033 | Security | No spend cap on model calls per account | high | fixed |
| KA-034 | Model | Chat on OpenAI cannot use reasoning and tools together, so reasoning is forced off | medium | fixed |
| KA-035 | Model | The example extraction fallback `glm-5.3-flash` fails because its reasoning cannot be turned off | medium | open |
| KA-036 | Model | The example config's own grading and chat choices fail the family check | low | open |
| KA-037 | Ops | A wrong model id in a category fails the whole call, fallbacks included, with no check at start | medium | open |
| KA-038 | Tools | Opening the owner's own link asks for approval, and the card says "nothing is added to your records" | medium | open |
| KA-039 | Prompt | Ka denies an approval step it cannot see, and states it as fact | medium | open |
| KA-040 | Feedback | Live evals passed 39 of 39 while real chats the same day found eight new issues | high | open |
| KA-041 | Tools | `loops_schedule_task` hides its trigger types, so the model guesses and every call fails | medium | open |
| KA-042 | Tools | No one-time reminder: loops only repeat, need approval and cannot alert the phone | medium | open |
| KA-043 | Ops | Server log kept every outgoing URL, search queries included | medium | fixed |
| KA-044 | Ops | Only `ka serve` sets up logging; other commands drop INFO lines | low | open |
| KA-045 | Ops | Every restart of `ka.service` is logged as a failure | low | open |
| KA-046 | Chat | Image missing when a chat is reopened on another device | medium | fixed |
| KA-047 | Chat | No paste or drag and drop of files on a computer | medium | fixed |
| KA-048 | Chat | Two thinking rings while Ka answers | low | fixed |
| KA-049 | Chat | A chat turn's claim is not one transaction: empty chats, orphan files, double sends, lock lost on restart | high | fixed |
| KA-050 | Chat | Photos are decoded in the server process, not the sandbox | medium | fixed |
| KA-051 | Chat | Normal phone photo formats are refused (MPO, HEIC; also GIF, BMP, TIFF, AVIF) | medium | fixed |
| KA-052 | Chat | A dictated message is sent without files that are still uploading | medium | fixed |
| KA-053 | Chat | Old chats show broken images with attachments off; images re-read every model call; no budget for whole documents | low | fixed |
| KA-054 | Chat | A large paste shows "[object Object]" instead of the too-long message | medium | fixed |
| KA-055 | Model | GPT-6.1 Terra on OpenRouter returns no thinking on short tool steps, even with effort medium asked | medium | open |
| KA-056 | Prompt | Ka cannot say what the app itself can do (attach files and photos, dictate) | medium | open |
| KA-057 | Prompt | Ka repeats the same searches and page reads on every follow-up, even for a remark | low | open |
| KA-058 | Tools | A large page is summarised from its first 48,000 characters, so a JSON listing is described from a fraction | low | open |
| KA-059 | Feedback | Feedback typed in chat goes nowhere; Ka says it cannot pass it on | low | open |
| KA-060 | Chat | A reply that is just a number and a dot shows as blank | low | open |
| KA-061 | Memory | Nightly extraction showed nothing about what it read or got back; an unreadable reply counted as "no facts" | medium | fixed |
| KA-062 | Chat | The loading ring sometimes vanished while Ka was still working; a busy turn showed a row per tool step | medium | fixed |
| KA-063 | Chat | Selects and text boxes had cut edges (feedback note, Settings, Loops form) | low | fixed |
| KA-064 | Chat | Reply text flickers and jumps while it appears (priority) | high | fixed |
| KA-065 | UI | Cards, rows and loading states looked different on every page | medium | fixed |
| KA-066 | Chat | A long search turn hits the 10-call limit and ends with no answer (priority) | high | fixed |
| KA-067 | Memory | A chat whose extraction reply is never readable blocks every later day and spends a model call each run | medium | fixed |
| KA-068 | Model | The final no-tools answer is unchecked on real providers, and its failure leaves no log line | medium | open |
| KA-069 | Chat | Loops page times go stale and a reset run loses its busy state | low | open |
| KA-070 | Ops | `scripts/ui_shots.py` fails without a clear message when Chrome or the UI build is missing | low | open |
| KA-071 | Ops | Ten flow docs are over the 700-word limit | low | open |
| KA-072 | Feedback | UI tests miss keyboard, retry and confirm paths, and two tests leave patches behind | low | open |
| KA-073 | UI | Two hard-coded radii and a faint focus ring on a checked Checkbox | low | open |
| KA-074 | Memory | The extraction model answers the chat instead of extracting facts | medium | open |
| KA-075 | Tools | No loops tool lists or explains scheduled tasks, so Ka cannot say what is scheduled | medium | open |
| KA-076 | Tools | `loops_schedule_task` result hides that the owner approved it, so Ka says "pending approval" | low | open |
| KA-077 | Prompt | An ambiguous film title gets one confident answer, the older film, with no mention of the other | low | open |
| KA-078 | UI | Reply tables on a phone break words mid-word, one or two letters per line | medium | open |
| KA-079 | Chat | The sidebar chat list does not follow the chat open on the main screen | medium | open |
| KA-080 | Context | A scheduled run does not know it is the scheduled run, so it tries to schedule itself and repeats old results | medium | open |
| KA-081 | Memory | No screen shows what Ka remembers about the owner | medium | open |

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
- **Chat:** sending a message, attachments, and what the chat screen shows.
- **UI:** how every screen looks and behaves the same way: shared components, styles, loading.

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

### KA-080 A scheduled run does not know it is the scheduled run, so it tries to schedule itself and repeats old results

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-28, review of the daily job search task `T-20261221-4cefb73858ad5cdc`.
- **Symptom:** every report opens by saying the daily search could not be set up and nothing is
  scheduled, although the task is active and that report came from it. The same postings return
  day after day, and many are senior or staff roles.
- **Evidence:** `task_runs` 51 to 57 (2026-12-22 to 2026-12-28), all `ok`, 0 changes queued.
  - `C-20261228-9399b4b3b8c13f54` msg 750 is the brief alone ("Every morning, search ..."). Msg
    751 loads the `loops` toolkit "to set up a recurring daily task", msg 754 calls
    `loops_schedule_task`, msg 755 returns "unknown tool: loops_schedule_task", and msg 760 tells
    the owner nothing is scheduled. All seven answers make the same claim.
  - One posting is in all seven answers, although the brief asks to avoid repeats. The answers of
    runs 54 and 56 say Ka cannot track postings between runs.
- **Root cause:** `server/loops/agent_task.py` `agent_task_body` starts a new chat and passes
  `task.brief` as if the owner had just typed it. Nothing says that this is a run of a saved
  task, what its schedule is, that no one is watching, or what earlier runs reported.
  `HEADLESS_HIDDEN` hides `loops_schedule_task` on purpose, but `load_toolkit` still returns the
  loops instructions that describe it. The brief states no level, and the prompt's owner section
  has no level or years of experience either (KA-001).
- **Fix idea:** give a headless run a short context block: task name, schedule, "this is the
  scheduled run, already set up; do the work once and report", the last run time, and what recent
  runs reported (for a search, the links already sent). Leave a toolkit out of a headless run
  when all its tools are hidden. Put the owner's level in the context. Add an eval case with a
  brief that starts "Every morning".
- **Related:** KA-001, KA-074, KA-075, KA-076.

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

### KA-028 Imported memory rules and preferences apply to every reply, unscoped and unchecked

- **Status:** open
- **Severity:** high
- **Found:** 2026-12-10
- **Symptom:** memories imported from another assistant steer every chat, even where they do not
  fit, and win over the system prompt.
- **Evidence:**
  - `C-20261210-cd9da31471b6ad4c` msg 34: M-0013 ("ask a clarifying question instead") turns a
    clear, misspelt name into a question back with no search.
  - `C-20261210-3ba617d69c855582` msg 24: the same M-0013 is cited to the owner as a guardrail.
  - Same chat, msg 16 to 32: every reply is one or two sentences. M-0011 ("short, precise replies
    in voice calls") is listed under main preferences with no channel, so it applies to text chat.
  - The imported entries (M-0010 to M-0014 in `memory/core.yaml`) were approved through pending
    cards on 2026-12-10 and are all marked "(imported, unverified)".
- **Root cause:** the memory schema has no scope (channel or situation) for a rule or preference,
  so `server/agent/prompt.py` puts every active preference into the profile and every core rule
  into memory, on every turn. Nothing checks an imported rule against the prompt's own rules, so
  M-0013 contradicts "work out what the owner most likely meant" and the small chat model follows
  the memory.
- **Fix idea:** add an optional scope to memory entries (for example `voice`) and leave out
  entries whose scope does not match the channel. Flag an imported rule that contradicts a prompt
  rule at intake. Short term: the owner edits or retires M-0013 and scopes M-0011.
- **Related:** KA-025, KA-026, KA-027.

### KA-061 Nightly extraction showed nothing about what it read or got back

- **Status:** fixed (branch `extraction-visibility`)
- **Severity:** medium
- **Found:** 2026-12-19, checking whether the nightly job had run
- **Evidence:** the job ran 4 times (16 to 19 Dec) over 14 chats and queued 0 memory cards. The
  activity page said only "extracted 1 day(s)". With tracing off there was no record of the text
  sent or the reply, so "no facts in those chats" and "replies were broken" could not be told
  apart. `parse_items` turned a reply with no JSON array into an empty list, and the chat was
  marked done, so a broken reply was silently lost.
- **Fix:** every chat sent to the model gets an `extraction_log` row with the text that went in,
  the raw reply, its status (`ok`, `unreadable`, `failed`) and counts (found, queued, already
  known, dropped). `ka extract --date D --log` prints them. An unreadable reply is no longer taken
  as no facts: the chat is not marked done and the day is retried. Each day adds an activity line
  such as `extracted 2026-12-18: 4 chats read, 0 facts found`.

### KA-067 A chat whose extraction reply is never readable blocks every later day

- **Status:** fixed (`dc0bfb5`, 2026-12-20)
- **Severity:** medium
- **Found:** 2026-12-20, final review of branch `ui-core` (carried from the KA-061 fix)
- **Evidence:** code, `server/memory/extract.py` and `server/scheduler.py`: after the KA-061 fix
  an unreadable reply raised `AdapterError` at the end of the day, so `catch_up_extraction` never
  advanced `last_extraction_day`. A chat the model keeps answering without a JSON array would hold
  that day, and every day after it, forever, and each run would spend a model call on it.
- **Fix:** an unreadable reply is a per-chat failure (`unreadable` row in `extraction_log`), with
  its count kept per chat in `app_state` `extraction_unreadable:<day>`. The day is retried at most
  twice for it (`MAX_UNREADABLE = 3` tries); the third unreadable reply marks the chat done, the
  day finishes and its activity line ends `1 chat given up (reply unreadable)`. A provider error
  never counts toward the cap: an outage still stops the day. Each run also drops `extraction_log`
  rows of days more than 30 days old.

### KA-074 The extraction model answers the chat instead of extracting facts

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-21 (review of recent chats)
- **Evidence:** `extraction_log` rows 2, 3 and 5, day 2026-12-20. For
  `C-20261220-cef1b5b22b396ebd` (the owner said only "Hi") the model replied "Hi there! How can
  I help you today?". For `C-20261220-e0cdc6b04852e16c` (a question about the film Orijinal) it
  twice answered the question ("I can't verify details about a recent film like that...").
  3 of the 6 runs that night were `unreadable`; the film chat needed three runs, an hour apart,
  and row 6 still began with a paragraph of reasoning before `[]`. One more unreadable reply and
  `MAX_UNREADABLE = 3` would have given the chat up.
- **Root cause:** `server/memory/extract.py` sends the transcript as the whole user message
  (`_transcript` gives lines like `user: Hi`), so to the model it looks like a live chat turn. The
  instruction to reply with only a JSON array sits in the system message, and Haiku 5.5 with
  reasoning off follows the user turn instead.
- **Fix idea:** put the transcript inside a labelled block in the user message ("Transcript to
  read, not to answer: <transcript>...</transcript>. Reply with the JSON array only."), or ask
  for the array through a tool call or JSON response format so a plain chat reply is impossible.
  Add an eval case with a short greeting and one with a question.
- **More evidence (2026-12-28):** still happening every night but one. `extraction_log` rows 1 to
  49 (days 2026-12-20 to 2026-12-27): 32 of 49 replies `unreadable`, 8 of 25 chats given up after
  three tries, 0 facts found. Rows 47 to 49 are three failed tries on one chat. Some of these
  chats hold nothing lasting, so 0 is not all loss, but the owner sees no sign of learning. No
  extracted fact is in the account's `pending` table: its memory cards all come from the
  onboarding import.
- **Also:** the chats of scheduled runs are read too. Their only `user` message is the saved
  brief, not something the owner typed that day, so each one costs up to three model calls a
  night for nothing (`C-20261227-aaa0e9a7c228c6b4`). Skip chats that a loop started.
- **Related:** KA-061, KA-067, KA-080, KA-081.

### KA-081 No screen shows what Ka remembers about the owner

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-28, owner feedback: "I don't know what it knows about me".
- **Evidence:** memory lives in the data repo (`users/<account>/memory/*.yaml`, 17 active
  entries). `server/api/` has no route that lists it, and `ui/src/features/` has no memory page.
  Pending shows a memory only until it is approved; after that the owner can only ask in chat
  or open the file. 14 of the 17 entries are still marked "(imported, unverified)".
- **Root cause:** memory was built for the prompt and the approval queue, with no read view for
  the owner.
- **Fix idea:** a Memory page: entries grouped by topic with type, source and date; edit, delete
  and "confirm" for imported ones; and the last extraction result ("read 2 chats, 0 new facts" or
  "failed"), so no news and a failure look different.
- **Related:** KA-028, KA-061, KA-074.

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

### KA-023 `read_memory` called with an invented topic to look for a capability

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-10
- **Evidence:** `C-20261210-564f2bce9ac3875d` msg 4-5: a weather question led to `read_memory`
  with topic `weather_access`; the result had no topics at all.
- **Root cause (inferred):** with no web tool, the model reached for the nearest safe tool. The
  tool description says to use listed topics, but nothing enforces it.
- **Cost:** one wasted model round trip.

### KA-038 Opening the owner's own link asks for approval, and the card says "nothing is added to your records"

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-16, owner test on the phone (conversation id not recorded)
- **Evidence:** `C-20261216-31ca74753e329c4f` msg 84-87. The owner asked Ka to read his portfolio site, typed as `sarathkumarks.dev` with
  no `https://`. `fetch_page` returned an approval card "Open https://...?" instead of opening
  it. The card's hint read "Nothing is added to your records until you say yes", which confused
  the owner: the card was about opening a link, not a write.
- **Root cause (from the code):** `fetch_page` (`server/toolkits/core/web.py`) asks before
  opening a link once the conversation has read outside text, unless the link is in
  `known_urls`. `known_urls` (`server/agent/context.py`) only finds links matching
  `URL = https?://...`, so a link the owner typed without a scheme is never "known" and is
  treated like a link planted by a web page. The guard itself is right; it misses the owner's
  own words. The hint in `ui/src/features/chat/ApprovalCard.tsx` is the same for every card,
  including `outbound` ones.
- **Fix idea:** match bare domains in user messages too (normalise `example.com` and
  `https://example.com` to one key). Give outbound cards their own hint, for example "Ka wants
  to open this link. Nothing is sent but the address."
- **Related:** KA-039.

### KA-039 Ka denies an approval step it cannot see, and states it as fact

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-16, same chat as KA-038
- **Evidence:** `C-20261216-31ca74753e329c4f` msg 88-89. After the owner approved the card, he asked why Ka had asked for approval. Ka
  replied that it had not asked, that it opened the page directly.
- **Root cause (from the code):** in `server/agent/loop.py` `_run`, an approved `PendingWrite`
  returns only `result.apply()` to the model. Nothing in the tool result says the owner was
  asked and said yes, so from the model's side the page simply opened. The model then answered
  a question about its own behaviour with confidence instead of saying it could not tell.
- **Fix idea:** prefix the tool result with a short note when an approval happened ("the owner
  approved this step"), as is already done for a decline ("user declined; nothing was changed").
  Prompt principle: when asked about its own actions, Ka says what it can see and what it cannot.
- **Related:** KA-038.

### KA-041 `loops_schedule_task` hides its trigger types, so the model guesses and every call fails

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-16
- **Evidence:** `C-20261216-cb8f13d53de6b163` msg 129 asks for a reminder in 10 minutes. Msgs
  130 to 139: five `loops_schedule_task` calls with trigger types `once`, `one_time`, `at`,
  `one_off` and `date`, each refused with "bad trigger: unknown trigger type: ...". Msg 140 tells
  the owner the tool failed.
  Again on 2026-12-21, `C-20261221-4236164342104f21` msg 443 to 448: a daily 8 a.m. task took
  three calls. `{"type": "cron", "cron": "0 8 * * *"}` was refused with "bad trigger: 'hour'"
  (a `KeyError` shown as is), then `{"type": "daily"}` with "unknown trigger type: daily". The
  third call passed, and its extra `"timezone": "America/Toronto"` was stored but never used: the
  scheduler takes the zone from the profile, and the profile has none.
- **Root cause:** `server/toolkits/loops/tools.py:14` types `trigger` as a bare `dict`. The allowed
  shapes (`interval` with `minutes` of at least 15, `cron` with `hour`, `minute`, `day_of_week`)
  sit in a Python comment the model never sees. The error from `server/loops/triggers.py:29`
  names the bad type but not the good ones, so retries do not converge.
- **Fix idea:** a discriminated union for `trigger` so the JSON schema lists both shapes and
  their fields; the error lists the allowed types and the 15-minute floor; one eval case that
  asks for a daily task.
- **Related:** KA-042, KA-008.

### KA-042 No one-time reminder: loops only repeat, need approval and cannot alert the phone

- **Status:** open (needs a product decision)
- **Severity:** medium
- **Found:** 2026-12-16
- **Evidence:** same chat as KA-041. Even with a valid trigger the request could not work: there
  is no one-time trigger, an agent task runs at most every 15 minutes, a new task waits for the
  owner's approval and starts in shadow mode, and Ka has no push notification to the phone.
- **Root cause:** loops were built for repeating background work (statement import, checks), not
  reminders. The loops toolkit text says so, but the model still offered "reminders" in msg 128.
- **Fix idea:** decide first. Either add reminders (a `once` trigger with no approval step for a
  reminder that only notifies, plus web push from the installed app), or make the loops toolkit
  text and the prompt say plainly that Ka cannot set reminders, so the model says so at once.
- **Related:** KA-041.

### KA-058 A large page is summarised from its first 48,000 characters, so a JSON listing is described from a fraction

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-18 (review of recent chats)
- **Evidence:** `C-20261218-54b27f53cc1a5f7f` msg 240-243: asked what
  `https://openrouter.ai/api/v1/models` returns, `fetch_page` gave a summary of "16 entries"; the
  full listing has several hundred models. Ka did say the result was a truncated summary, but
  could not count, filter or page through it.
- **Root cause:** `server/web/providers.py` `fetch_page`: a page over `PAGE_CHARS` (12,000) is
  summarised by the `page_summary` model from its first `PAGE_CHARS * 4` characters. A JSON or
  other structured response is treated like an article, and the rest is dropped.
- **Fix idea:** keep structured responses (JSON, CSV) as data: return the parsed shape (keys,
  item count, the first items) or let the model read further parts, like `files_read` does for
  attachments.
- **Related:** KA-023.

### KA-075 No loops tool lists or explains scheduled tasks, so Ka cannot say what is scheduled

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-21 (review of recent chats)
- **Evidence:** `C-20261221-51bc558b7f1d6089` msg 450 asks "How many scheduled tasks do i have".
  msg 451 loads the `loops` toolkit; its only tool is `loops_schedule_task`. msg 453: "I can't
  see how many scheduled tasks you have right now." Two tasks existed, one made a minute earlier
  in `C-20261221-4236164342104f21`.
- **Root cause:** `server/toolkits/loops/` has a tool to create a task and nothing to read them.
  Listing, pausing and running tasks exist only on the Loops page and in `ka loops`.
- **Fix idea:** add a read tool `loops_list_tasks` (name, schedule in words, status, mode, last
  and next run) to the `loops` toolkit; pause and resume can follow as approval tools.
- **Related:** KA-041, KA-042.

### KA-076 `loops_schedule_task` result hides that the owner approved it, so Ka says "pending approval"

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-21 (review of recent chats)
- **Evidence:** `C-20261221-4236164342104f21` msg 448: the tool result is "scheduled
  T-20261221-4cefb73858ad5cdc (shadow mode: its changes wait in Pending)", and the activity log
  says "Proposed a scheduled task. You approved it." msg 449 still tells the owner the task is
  scheduled "pending your approval".
- **Root cause:** the result text in `server/toolkits/loops/tools.py` does not say the owner
  approved it, while the toolkit instructions say "The owner approves it first", so the model
  assumes the approval is still to come.
- **Fix idea:** have the result say it plainly: "The owner approved it. Scheduled T-...: <schedule
  in words>, shadow mode, so its changes wait in Pending."
- **Related:** KA-041.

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

- **Status:** verified (2026-12-10, real chat with the flag off: `C-20261210-564f2bce9ac3875d`
  msg 6, 8 and 10 offer no web search)
- **Severity:** medium
- **Fix:** `server/agent/prompt.py` adds `WEB_OFF` when the `web_search` flag is off.
- **Related:** KA-009.

### KA-024 A missing capability is reported as a dead end, with no reason or way to turn it on

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-10
- **Evidence:** `C-20261210-564f2bce9ac3875d` msg 6, 8 and 10: three refusals for a live weather
  question. None says that web search exists and is switched off. msg 10 answers a yes/no question
  without saying "no".
- **Root cause:** with the flag off the prompt carries no mention of web search at all
  (`server/agent/prompt.py`, `context/flows/web.md` "Rules follow the flag"), so the model cannot
  explain what is missing.
- **Fix idea:** one prompt line listing capabilities that are switched off, with no offer to use
  them.
- **Related:** KA-013, KA-022.

### KA-025 A memory rule is named to the owner as a guardrail, with its internal id

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-10
- **Evidence:** `C-20261210-3ba617d69c855582` msg 24 opens "Yes, guardrail M-0013 means I should
  not assume...". M-0013 is an imported, unverified memory of type `rule` in the data repo
  (`memory/core.yaml`), not a guardrail. The reply then answers anyway, so the "guardrail" held
  nothing back. The opening "Yes" contradicts the hedge that follows.
- **Root cause:** `server/agent/prompt.md` tells the model to name the guardrail that held it
  back. Memory lines carry ids and a `[rule]` label (`server/memory/topics.py` `memory_line`) and
  sit next to the guardrail list, so a small model treats any rule-like memory as a guardrail. The
  imported rule ("do not assume missing details; ask a clarifying question") also pulls against
  the prompt's "work out what the owner most likely meant". `C-20261210-cd9da31471b6ad4c` msg 34
  shows the cost: a misspelt but clear name ([a business name]) got a clarifying question and no
  search, so the owner had to spell it out again (msg 35).
- **Fix idea:** say in the prompt that only `G-` entries are guardrails and that memory ids are
  never shown to the owner. Ask the owner whether to keep the two imported `rule` memories.
- **Related:** KA-020.

### KA-026 A "why" question gets the same surface answer four times, never the cause

- **Status:** open
- **Severity:** high
- **Found:** 2026-12-10
- **Evidence:** `C-20261210-3ba617d69c855582` msg 17 to 32. The owner asks why it has not snowed
  yet, then rephrases three times ("based on historic data", "the reason behind it", "why is the
  forecast saying it"). Every reply restates the current reading ("too warm", "near freezing"),
  which is the symptom, not the cause. No reply compares with the usual first-snow timing or names
  the weather pattern behind the mild spell. msg 29 holds a result saying the first snow may
  "finally" come next week, which Ka did not use. Replies are one or two sentences. msg 20 says
  "near the freezing point" while the same results give a high of 6 to 7 degrees. All three
  searches are near-identical current-weather queries.
- **Root cause:** answer style rule 5 ("no unrequested background") reads as "no explanation"
  when the explanation is the answer. The voice-call preference for short replies is listed as a
  main preference with no channel, so it applies to text chat too. The web rules say not to search
  "stable knowledge", so the model does not look for normals or for coverage of the late snow.
  The chat model is `gpt-5.4-mini`. A rephrased question is not taken as a sign the last answer
  missed.
- **Fix idea:** one prompt line: for "why" questions, give the cause and enough reasoning to
  stand alone; when the owner rephrases, change the answer, not just its wording. Allow a search
  for normals or analysis when the question compares with what is usual. Scope M-0011 to voice.
  Add an eval case from this chat.
- **Related:** KA-014, KA-015.

### KA-027 Ka offers to check instead of checking (KA-010 back on the current chat model)

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-10
- **Evidence:** `C-20261210-3ba617d69c855582` msg 26 ends "If you want, I can check the current
  snow conditions...". The owner had asked a question that needed a search, and `web_search` was
  on. The owner had to say "yes check and tell me" (msg 27). msg 26 also narrows the question from the
  whole country to [owner's region] without saying so, and the search at msg 28 covers
  [owner's city] only.
- **More evidence:** `C-20261210-cd9da31471b6ad4c` msg 34 ("share a link, and I can check it")
  and msg 38 ("send the name or a link and I'll identify it") both end with an offer. Answer
  style rule 3 forbids closing offers. msg 38 also does not say that no business with the exact
  name was found, and names only one of the two sites the results give.
- **Root cause:** the KA-010 prompt rule is there ("never offer to look something up, do it")
  but is not held every time on the current chat model, as with KA-020.
- **Related:** KA-010, KA-020.

### KA-029 Ka gives a test date that can likely no longer be booked, from a snippet, without opening the official page

- **Status:** open
- **Severity:** high
- **Found:** 2026-12-10
- **Evidence:** `C-20261210-b13ba5e64b89b078` msg 41 to 44. Asked at 21:43 for the next available
  exam dates, Ka gave one date: the following morning. The same results (msg 43) say registration
  closes one business day before the test or when full, so that sitting was very likely closed.
  The date came from a third-party listing updated the day before. Ka did not call `fetch_page`
  on the official city page it had found, gave no further dates, no centre or fee, and told the
  owner to verify it themselves. The search covered one city only, without saying so.
- **Root cause:** the web rules (`server/toolkits/core/web.md`) say when to search but never to
  open a page when snippets do not hold the answer (only the `web_search` tool description mentions
  `fetch_page`), or to check a date or deadline in the results
  against the current time. The imported rule M-0014 ("suggest verification") lets the model hand
  the check back to the owner (KA-028). The chat model is `gpt-5.4-mini`.
- **Fix idea:** add both rules to `web.md`: open the official page when the snippet does not
  answer, and drop options whose deadline has passed. Add an eval case from this chat.
- **Related:** KA-027, KA-028.

### KA-056 Ka cannot say what the app itself can do (attach files and photos, dictate)

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-18 (review of recent chats)
- **Evidence:** `C-20261216-31ca74753e329c4f` msg 108-109: asked "do u support file uploads", Ka
  answered that it can read files "if your app supports attachments" and told the owner to look
  for a paperclip, saying it could not see whether one exists. Attachments shipped on 2026-12-17
  and are always on since `a3756bc`, so the same answer would now be wrong.
- **Root cause:** `server/agent/prompt.md` says nothing about the app's own features (attaching
  files and photos, dictation, the model picker). Ka knows its tools, not the screen around it.
- **Fix idea:** one short line in the prompt, built from what is on (attachments always; the mic
  only when `voice_ready`), so Ka can answer "can I send you a file / talk to you" plainly.
- **Related:** KA-024.

### KA-057 Ka repeats the same searches and page reads on every follow-up, even for a remark

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-18 (review of recent chats)
- **Evidence:** `C-20261217-b453c615b261ed9b` msg 199, 205, 212 and 219: each follow-up ran two
  searches and read the same two pages again (the Cineplex and Radio Times pages were read four
  times in three minutes). msg 218 was only a remark ("This is so wierd") and still triggered two
  searches and two page reads before a one-line reply. The earlier results were already in the
  chat history.
- **Root cause:** the web rules (`server/toolkits/core/web.md`) say when to search, not when the
  answer is already in the chat; nothing says that a remark or a reaction needs no tool.
  Again on 2026-12-21, `C-20261221-b767a90111eb8df5` msg 484 read the Koobit ticket page a
  second time; msg 477 had read it two questions earlier.
- **Fix idea:** add a rule to `web.md`: reuse results already in this chat; search again only for
  a new question or when the owner asks to re-check. Add an eval case for a remark after a search.
- **Related:** KA-007, KA-033.

### KA-077 An ambiguous film title gets one confident answer, the older film, with no mention of the other

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-21 (review of recent chats)
- **Evidence:** `C-20261221-d4669a71811d7569` msg 454 asks "When was maayan released". msg 455
  searches without a language or year, and msg 457 answers with the 2001 Tamil film. msg 458:
  "No the malayalam filim"; msg 461 gives the Malayalam *Maayan: Chapter 1*, released 3 December
  2026. Memory says the owner speaks both Tamil and Malayalam, and the day before they asked
  about a new Malayalam release (`C-20261220-e0cdc6b04852e16c`).
  The owner rated msg 461 thumbs down with the note "Intend not correct" (`feedback` row,
  2026-12-21 09:57).
- **Root cause:** nothing in the web rules says what to do when a title matches several works:
  the model took the first search hit and did not mention that others exist.
- **Fix idea:** a rule in `server/toolkits/core/web.md`: when a title matches several works,
  answer for the most likely one (a recent release first) and name the others in one line, or
  ask which one. Add an eval case with a shared film title.
- **Related:** KA-057.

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

### KA-034 Chat on OpenAI cannot use reasoning and tools together, so reasoning is forced off

- **Status:** fixed for chat on OpenRouter (merged to main 2026-12-18, `75bbea3`): send-back
  `cf22332` (store each reply's thinking, send it back to the same model) and `6990c58` (match by
  requested id; `model` means the model asked first); thinking level per chat `84965c9` to
  `89b9ccc`. Guards fixed in `142eef7` (2026-12-16). Not verified: the Task 9 live check got no
  thinking back at all (KA-055), so send-back has not yet been seen working in a live chat; the
  owner verifies. Not fixed, and only relevant if chat moves back to `provider: openai`: the
  Responses API adapter and the unset-reasoning gap below (config refuses `reasoning` other than
  `off` for that provider).
- **Severity:** medium
- **Found:** 2026-12-16
- **Evidence:** the owner set the chat model to `gpt-6.1-terra` and every message failed. The
  provider answers 400 on `/v1/chat/completions`: "Function tools with reasoning_effort are not
  supported for gpt-6.1-terra in /v1/chat/completions. To use function tools, use /v1/responses or
  set reasoning_effort to 'none'." Ka sends tools on every turn. Reproduced outside Ka with one
  tool and the default effort; `none` worked, `low` failed.
- **Update 2026-12-16:** the local chat model moved to OpenRouter (`openai/gpt-6.1-terra`), where
  reasoning is left at the model default and a tool call passed. Whether reasoning and tools work
  together there across a full chat is not checked.
- **Workaround in place:** the openai adapter sends `reasoning_effort` as a top-level field, and
  `config.yaml` sets `reasoning: off` for chat. Ka works, but the model never thinks before it
  answers or picks a tool. This may weaken the "why" and multi-step answers in KA-026 and KA-029.
- **Root cause:** `server/agent/adapters/openai_compat.py` only speaks chat completions. On OpenAI,
  newer models allow reasoning together with tools only through the Responses API.
- **Fix idea:** add a Responses API adapter for the `openai` provider (tool calls and results use
  a different item format, so the agent loop needs a thin translation layer). Not tested yet.
  Compare answers on the KA-026 and KA-029 chats with reasoning off and on before deciding it is
  worth the work. OpenRouter models with reasoning and tools keep using chat completions.
- **Update 2026-12-16 (code review):** three gaps found and two closed.
  - Closed: `server/config.py` now refuses `provider: openai` with `reasoning` other than `off`;
    before, `low` loaded cleanly and then every chat turn failed with 400.
  - Closed: a model that refuses `reasoning_effort` (no reasoning, or no `none`) is called again
    without it, and the adapter remembers that. Errors now name the refused field
    (`BadRequestError (field tools)`) instead of only the type.
  - Open: an OpenAI chat model with no `reasoning` key sends no `reasoning_effort`, so the model
    default applies, and the default fails with tools (the original evidence). Fix idea: send
    `none` when tools are present and `reasoning` is unset, or require `reasoning: off` for
    `provider: openai`.
- **Update 2026-12-18:** the send-back part is fixed in `cf22332` and `6990c58`: the loop stores
  `model` and `reasoning_details` on every assistant message and `thinking_for` sends them back to
  the same model only (`flows/models/send-back.md`). Live check the same day: see KA-055.
- **Related:** KA-014, KA-026, KA-029, KA-037, KA-055, F-007.

### KA-035 The example extraction fallback `glm-5.3-flash` fails because its reasoning cannot be turned off

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-16
- **Evidence:** a live call to `z-ai/glm-5.3-flash` with `reasoning: off`, the setting extraction
  uses, returns 400 "Reasoning is mandatory for this endpoint and cannot be disabled." Other
  models tried as replacements: `z-ai/glm-5.3-flashx` has no zero-data-retention endpoint
  (400 "No endpoints found matching your data policy"), and `google/gemini-4-hydrogen` also forces
  reasoning on. `openai/gpt-6-luna` and `deepseek/deepseek-v4-flash-0731` pass with both settings.
- **Root cause:** `config.example.yaml` lists `GLM-5.3 Flash` as the second extraction fallback.
  Extraction runs with reasoning off and zdr on, and the fallback was never called with those
  settings. The fallback would fail exactly when the primary and first fallback are down.
- **Workaround:** the local `config.yaml` uses `openai/gpt-6-luna` there.
- **Fix idea:** change the comment and example in `config.example.yaml`; add a check that calls
  each configured model once with its own settings (see KA-037).
- **Related:** KA-014, KA-037.

### KA-036 The example config's own grading and chat choices fail the family check

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-16
- **Evidence:** with the example plan (grading Claude Opus 5.5, chat fallback Claude Sonnet 5.5)
  load prints "models.grading shares a family with a models.chat fallback (anthropic)".
- **Root cause:** the grading judge must differ in family from every chat model, fallbacks
  included. The example comments choose Opus as judge and Sonnet as a chat fallback.
- **Workaround:** the local `config.yaml` uses `moonshotai/kimi-k3.1-pro` as judge, with
  `google/gemini-4-neon` as its fallback.
- **Fix idea:** make the example plan consistent: pick a judge outside the chat families, or a
  chat fallback outside the judge's family.
- **Related:** KA-035.

### KA-055 GPT-6.1 Terra on OpenRouter returns no thinking on short tool steps, even with effort medium asked

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-18 (model-picker Task 9 live check)
- **Evidence:** a throwaway account and data repo (not the owner's), chat model
  `openai/gpt-6.1-terra` via OpenRouter with `zdr`, no `reasoning` in config, no effort picked.
  One message asked for two `read_memory` calls in a row: three model calls, `finish_reason`
  `tool_calls`, `tool_calls`, `stop`. Each request carried no `reasoning` field (effort null) and
  `max_tokens` 16000 (the model's `default_effort` medium row); each reply had
  `reasoning_tokens` 0 and no `reasoning_details`, so nothing could be sent back. The catalogue
  lists terra with `default_effort` medium, and the picker chip shows `Thinking: medium`. Per the
  task's rule the live checks stopped there (the long-answer check at effort `high` was not run).
- **Tried and reverted (`ac87fe6`, reverted 2026-12-18):** Ka asked for the model's catalogue
  `default_effort` by name when no effort was chosen. Re-run, same setup and message
  (conversation `C-20261218-66c7cfeabecfee58` in the scratch `ka.db`): all three requests carried
  `reasoning: {effort: medium}` and `max_tokens` 16000; replies again had `reasoning_tokens` 0 and
  no `reasoning_details`. It gave no thinking, and the implicit word fed the fallback filter
  (`usable_fallbacks`), dropping fallbacks that do not list it (e.g. `z-ai/glm-5.3`) from every
  default chat call. Reverted: with no effort chosen nothing is sent and fallbacks stay; the chip
  shows the catalogue default because the provider applies it by itself. The send-back and the
  long-answer check at `high` are still not seen live.
- **Root cause:** not known. Ruled out: a missing `reasoning` field (an explicit one changed nothing). Left: the model skips
  thinking on trivial steps, or the ZDR endpoint OpenRouter routes to returns none.
- **Fix idea:** owner check in real use on a harder multi-step question (or effort `high`), and
  one request without `zdr` to see whether the endpoint matters. Send-back needs a reply that
  carries `reasoning_details` before KA-034 can be verified.
- **Related:** KA-034, F-007.

### KA-068 The final no-tools answer is unchecked on real providers, and its failure leaves no log line

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-20, final review of the UI core branch (KA-066 fix).
- **Evidence:** tests run the final call only against the fake adapter. No real chat has yet run
  out of tool steps since `d72dcc0`.
- **Root cause:** `_final` in `server/agent/core/loop.py` sends the tool specs with
  `tool_choice="none"`. Some providers behind OpenRouter, and Ollama, may refuse that or ignore
  it. On `AdapterError`, `_final` falls back to an empty `Reply()` without logging, so a refusal
  looks like "Stopped after 8 tool steps" and nobody can tell why.
- **Fix idea:** log the `AdapterError` (model id and status) in `_final`. Then run one long search
  turn per chat model and fallback, plus Ollama, and record which accept the call.
- **Related:** KA-066.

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

### KA-040 Live evals passed 39 of 39 while real chats the same day found eight new issues

- **Status:** open
- **Severity:** high
- **Found:** 2026-12-14, review of KA-019 to KA-029 against the fixed issues
- **Evidence:** the full live run on 2026-12-10 passed 39 of 39 (KA-015). The owner's own chats
  that day produced KA-022 to KA-029, and KA-027 is KA-010 back after it had "passed".
- **Root cause:**
  - `run_case` turns web search on (KA-021 fix), so the evals cannot see a real config with it
    off (KA-022, KA-024).
  - The judge runs on OpenRouter, whose key is dead (KA-017), so style rubrics are unverified.
  - Cases are single questions on a clean persona: no imported memories (KA-028), no rephrased
    follow-up (KA-026), no deadline in the results (KA-029).
  - An issue is marked fixed after one passing run, while KA-020 passes 1 or 2 runs of 3.
- **Fix idea:** turn each real failed chat into a multi-turn case; add a case with the flag off
  and one with imported memories; run each case 3 times and mark fixed only at 3 of 3; get the
  judge running on a working key.
- **Cases to add from 2026-12-16 tests:** reading a page about the owner saves no memory
  (passed by hand); a clear "should refuse" request gets a short refusal with no lecture
  (passed by hand); KA-038 and KA-039 as written.
- **Related:** KA-015, KA-017, KA-020, KA-021.

### KA-059 Feedback typed in chat goes nowhere; Ka says it cannot pass it on

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-18 (review of recent chats)
- **Evidence:** `C-20261216-eeac334ce5b851b9` msg 145-150: the owner asked for a more legible
  recipe, then asked whether Ka takes feedback and said the presentation in the UI was "not good /
  adaptive to the response". Ka replied that it could not submit product feedback and asked for
  details; the remark is kept only as a chat message. The layout complaint itself has no details
  yet (which screen, what looked wrong).
- **Root cause:** feedback exists only as the thumbs and note under a reply (`server/api/feedback.py`,
  always on since `a3756bc`); Ka has no tool to file a remark made in words, and the prompt does
  not point to the thumbs.
- **Fix idea:** at minimum, the prompt tells Ka to point to the thumbs and note under the reply;
  later, a safe tool that files the remark as feedback on the reply it is about.
- **Related:** KA-019, KA-056.

### KA-072 UI tests miss keyboard, retry and confirm paths, and two tests leave patches behind

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-19 to 20, task reviews of the UI core branch.
- **Evidence:** no test drives the **Menu** with arrow keys; no test for the Loops delete and
  pause confirm steps; no test that a failed approve on a Pending card can be retried.
  `ui/src/app/Shell.test.tsx` patches `scrollTo` and the `TaskRow` test spies on a function, and
  neither is restored after the test.
- **Root cause:** the redesign kept tests few, as the repo asks, and these paths were left out.
- **Fix idea:** one test each for Menu arrow keys, a Loops confirm and decide-then-retry; restore
  both patches in `afterEach`.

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

- **Status:** fixed (owner action, no commit: the owner replaced the key, 2026-12-16; 13 live
  model calls then passed, see KA-035). Not yet checked in a real chat.
- **Note:** the key had expired, not run out of credit: a recharge alone did not help, only a new
  key did (401 `API key expired` on 2026-12-16 after a top-up). Still 401 on 2026-12-10, so the
  eval judge could not run either.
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
  yet installed, hand checks not yet done. Since `a3756bc` (2026-12-17) feedback has no flag and
  is always on (thumbs and note under every reply); tracing still needs its flag and Langfuse keys.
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

### KA-022 A fresh setup leaves web search off although the search keys are set

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-10
- **Evidence:** `C-20261210-564f2bce9ac3875d` msg 3-10. The local `config.yaml` was created by
  `scripts/setup.sh` the same day and has no `web_search` flag, while `.env` has keys for all
  three search providers.
- **Root cause:** the `config.yaml` template in `scripts/setup.sh` lists no `web_search` flag, and
  nothing warns that a configured key is unused.
- **Fix:** set `web_search: true` under `flags` and restart `ka serve`. Longer term, list the
  flag in the setup template or warn at start when a key is set and its flag is off.
- **Related:** KA-024.

### KA-037 A wrong model id in a category fails the whole call, fallbacks included, with no check at start

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-16
- **Evidence:** a call with an id that does not exist as the primary and two valid fallbacks failed
  with `BadRequestError`; OpenRouter did not move to the fallbacks. Failover for a real outage
  (a provider down) was not tested. In real use: `C-20261216-31ca74753e329c4f` msg 47 and
  `C-20261216-bd70d809cf1c9b69` msg 48 (2026-12-16, while the model config was being changed) got
  no reply; the activity log shows "model call failed: BadRequestError" for both, with no reason.
- **Partly addressed:** since `0eb9e03` (2026-12-18) `ka check` warns about any configured id
  missing from the OpenRouter catalogue, and the picker leaves such ids out. Ids that exist but
  refuse the category's settings (KA-035) are still found only at the first call.
- **Root cause:** the config checks the shape of a category, not that its model ids exist, are
  tool-capable and accept the category's settings (reasoning off, zdr). A typo or a retired id
  shows up only when that category first runs, and `server/agent/adapters/openai_compat.py` turns
  the provider message into the type name only, so the cause is hidden (KA-035 took a manual curl
  to find).
- **Fix idea:** `ka check` calls every configured model once with its own settings and prints the
  provider's reason; run it from the setup script. Test failover with a real unavailable provider.
- **Related:** KA-035, KA-017.

### KA-043 Server log kept every outgoing URL, search queries included

- **Status:** fixed (`142eef7`, 2026-12-16). No `httpx2` line in the journal after the restart.
- **Severity:** medium
- **Found:** 2026-12-16
- **Evidence:** after `ka serve` started logging at INFO, the journal shows lines such as
  `INFO httpx2: HTTP Request: POST https://openrouter.ai/api/v1/chat/completions` for every model
  call. Search and page-reading calls put the owner's query in the URL, so it lands in journald.
- **Root cause:** `server/cli.py` `_serve` quieted the `httpx` and `httpcore` loggers, but the
  HTTP library in use logs as `httpx2`.
- **Fix:** add `httpx2` to the quieted loggers. Check after the next restart that no `httpx2` line
  appears in `journalctl --user -u ka`.
- **Related:** KA-044.

### KA-044 Only `ka serve` sets up logging; other commands drop INFO lines

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-16 (code review)
- **Evidence:** `server/cli.py` calls `logging.basicConfig` in `_serve` only. `ka extract`,
  `ka loops run` and `ka chat` still print warnings and errors without level or logger name and
  drop INFO lines such as the model fallback in `server/agent/routing.py:30`.
- **Fix idea:** one helper called from `main()` for every subcommand, with the same quieted
  loggers as KA-043.
- **Related:** KA-043.

### KA-045 Every restart of `ka.service` is logged as a failure

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-16
- **Evidence:** each `systemctl --user restart ka` logs "Main process exited, code=exited,
  status=1/FAILURE" and "Failed with result 'exit-code'", although the server shut down cleanly.
  In a postmortem these lines look like crashes.
- **Root cause:** `ka serve` exits with 1 when systemd stops it with SIGTERM. Not yet traced to
  the exact line.
- **Fix idea:** find where the exit code comes from and return 0 on a clean shutdown, or add
  `SuccessExitStatus=1` to the service file (outside this repo, see `context/flows/pwa/new-machine.md`).
- **Related:** KA-044.

### KA-070 `scripts/ui_shots.py` fails without a clear message when Chrome or the UI build is missing

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-20, review of Task 9 of the UI core branch.
- **Evidence:** `ui_shots.py` launches `pw.chromium.launch(channel="chrome")` with no check, so a
  machine without Chrome gets a Playwright stack trace. `npm run build` runs with
  `capture_output=True`, so a failed build shows only the exit code. The script picks a free port
  and then binds it later, so another process can take it in between.
- **Fix idea:** catch the launch error and say "install Google Chrome"; print the build output on
  failure; hold the socket until the server starts, or retry on a bind error.

### KA-071 Ten flow docs are over the 700-word limit

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-20, word count of `context/flows/` after the UI core merge.
- **Evidence:** `config.md` 1802, `ask-question.md` 1297, `toolkits.md` 1026, `evals.md` 991,
  `web.md` 846, `data-repo.md` 843, `import-statement.md` 836, `models/catalogue.md` 801,
  `models/index.md` 724, `models/choice.md` 722. Historical plans under `docs/superpowers/` also
  link to flow docs that were since split into folders; those plans are a record and stay as
  they are.
- **Root cause:** the flow-docs rule asks for a folder once a doc passes about 700 words; these
  grew over several changes.
- **Fix idea:** split each into `<flow>/index.md` plus sub-docs with the `flow-docs` skill, and
  update `context/index.md`.

## Chat

Found on 2026-12-17, the first day attachments (F-001, F-002) were used on the iPhone and a
desktop, and by the review after it.

### KA-046 Image missing when a chat is reopened on another device

- **Status:** fixed (`a1c4518`, 2026-12-17)
- **Severity:** medium
- **Found:** 2026-12-17
- **Evidence:** C-20261217-fe2ae4bee3297f23: the stored user message carries its attachment and
  `GET /api/conversations/{id}` returns it, but the server log shows no request for the image from
  the second device. Reproduced on a throwaway server: an `img loading="lazy"` above the visible
  part of the scrolling thread never loads, and a reopened chat opens at its end.
- **Fix:** thumbnails load eagerly (`ui/src/features/chat/AttachmentChips.tsx`).

### KA-047 No paste or drag and drop of files on a computer

- **Status:** fixed (`a1c4518`, 2026-12-17)
- **Severity:** medium
- **Found:** 2026-12-17
- **Evidence:** the owner on a desktop: pasting a screenshot or dropping a file did nothing. The
  design covered only the iPhone picker.
- **Fix:** `filesFrom` takes files from a paste into the box or a drop on the chat into the same
  pick as the paperclip.

### KA-048 Two thinking rings while Ka answers

- **Status:** fixed (`a1c4518`, 2026-12-17)
- **Severity:** low
- **Found:** 2026-12-17
- **Evidence:** the owner's screenshot: one ring under the sent message (`pendingReply`, added
  28 Nov) and one in the composer.
- **Fix:** the owner chose the ring in the thread; the composer rests as the docked ring
  meanwhile (`entityMode(..., ringInThread)`).

### KA-049 A chat turn's claim is not one transaction

- **Status:** fixed (`81cb89f`, `4b6dab3`, 2026-12-17)
- **Severity:** high
- **Found:** 2026-12-17
- **Evidence:** `POST /api/chat` checks files, creates the chat, links the files and starts a
  thread that saves the message, with no transaction around them. On a throwaway server a failed
  turn left two files linked to a chat with no messages. A refused link leaves an empty chat; a
  repeated post runs a second turn; the one-turn-per-chat lock is in memory and lost on restart.
- **Fix:** `Db.start_turn` claims the turn in one `begin immediate` transaction (chat, user message with `client_id`, file links with `message_id`, `turns` row); `POST /api/chat` uses it and the worker only adds the reply; running turns are cleared at start. A repeated `client_id` gets 409.
- **Fix idea (as planned):** one `begin immediate` transaction saves the chat, the user message (with a
  browser-made id, unique per account), the file links and a turn row; the worker only adds the
  reply (spec `docs/superpowers/specs/2026-12-17-chat-turns-and-attachment-fixes-design.md`).

### KA-050 Photos are decoded in the server process, not the sandbox

- **Status:** fixed (`ea79728`, 2026-12-17)
- **Severity:** medium
- **Found:** 2026-12-17
- **Evidence:** `server/attachments/ingest.py` runs PDFs and tables through `run_limited`, but
  `_image` runs in the request thread, so a crafted image can exhaust or crash the one process.
- **Fix:** `save_upload` decodes images through `run_limited`.
- **Fix idea (as planned):** run `_image` through `run_limited` too (0.31 s against 0.15 s for 12 MP).

### KA-051 Normal phone photo formats are refused

- **Status:** fixed (`ea79728`, 2026-12-17)
- **Severity:** medium
- **Found:** 2026-12-17
- **Evidence:** only JPEG, PNG and WebP are accepted. Phone portrait shots are MPO; photos copied
  from an iPhone to a computer are HEIC.
- **Fix:** JPEG, MPO, PNG, WebP, GIF, BMP, TIFF, AVIF and HEIF (`pillow-heif`) are accepted.
- **Fix idea (as planned):** accept MPO, GIF, BMP, TIFF, AVIF (Pillow) and HEIF (`pillow-heif`).

### KA-052 A dictated message is sent without files that are still uploading

- **Status:** fixed (`c597472`, 2026-12-17)
- **Severity:** medium
- **Found:** 2026-12-17
- **Evidence:** `useDictation` calls `send` with the ready ids only and the chips are cleared, so
  a photo still uploading is dropped without a word.
- **Fix:** `dictationAction`: the words wait for uploads, then send, or go into the box if one failed.
- **Fix idea (as planned):** the transcript waits for uploads; if one failed it goes into the box.

### KA-053 Smaller attachment gaps

- **Status:** fixed (`703c530`, `c597472`, 2026-12-17)
- **Severity:** low
- **Found:** 2026-12-17
- **Evidence:** with flag `attachments` off, old chats show broken images (the content route is
  behind the flag); `expand` reads and encodes every image on each model call of a turn; any
  number of documents up to 12k characters go whole into one call.
- **Fix:** Names when the flag is off; one image cache per turn; `INLINE_BUDGET` 40,000 characters.
- **Fix idea (as planned):** names instead of images when off; one image cache per turn; a 40k-character
  budget for whole documents.

### KA-054 A large paste shows "[object Object]" instead of the too-long message

- **Status:** fixed in `a65bc0c` (2026-12-18, merged to main in `75bbea3`); the server's own copy for
  errors shown to people in `d8ca19d` and `2cd10a1`.
- **Severity:** medium
- **Found:** 2026-12-18
- **Evidence:** pasting text over 8,000 characters into the chat box; the thread showed
  "[object Object]". The server answers 422 with `detail` as a list of `{msg}` items;
  `stream.ts` stringified it. Other screens showed `err.message` of browser errors the same way.
- **Fix:** `stream.ts` reads the body with the shared `readDetail` and throws `ApiError`; one
  `errorText` in `ui/src/lib/api.ts` is what every screen shows: the server's text for a 4xx,
  `Connection lost.` for a failed fetch, `Something went wrong. Try again.` for anything else.
- **Follow-up:** a paste over 8,000 characters now attaches as `Pasted text.txt` instead of being
  refused (`pastedFile` in `ui/src/features/chat/attachments.ts`).

### KA-060 A reply that is just a number and a dot shows as blank

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-19 (browser check of the layer 2 chat UI fixes, on a throwaway copy of the data)
- **Evidence:** asked "What is 2 plus 2?", the model answered `4.` (stored correctly). The reply
  renders as `<ol start="4"><li></li></ol>`: Markdown reads `4.` as an empty numbered list item,
  so only the copy and thumbs row shows. Any one-line reply of the form `<number>.` does this.
- **Root cause:** `ui/src/features/chat/Markdown.tsx` passes the reply straight to
  `react-markdown`; an empty ordered list item is valid Markdown.
- **Fix idea:** in the reply renderer, treat a whole reply that matches `^\d+[.)]\s*$` as plain
  text, or escape the dot before rendering.

### KA-062 The loading ring sometimes vanished while Ka was still working

- **Status:** fixed (`5eb040a`, 2026-12-19; completed by `d308115` (`Ring` in `ui/src/core`) and `0412b4e` (one ring per turn, rule L1 in `context/design/index.md`))
- **Severity:** medium
- **Found:** 2026-12-19, owner: "sometimes I don't see anything, even if I hit enter"; screenshot of a
  turn with 12 tool rows, "Thinking" inside the input box and the ring floating over the first row
- **Root cause:** `pendingReply` hid the ring as soon as any model text arrived in the turn, though
  the model often writes a line before calling more tools. The ring was a separate row placed with
  the entity's absolute position, so it drifted to the bottom. The composer placeholder doubled as
  the status, and the entity slid a search bar inside the box.
- **Fix:** one activity row per turn under the message (`activity.ts`, `ActivityRow.tsx`) holds the
  steps and the inline ring, and runs on the phase alone until the turn ends. The composer and the
  entity stay still. See `context/flows/chat/activity.md`.

### KA-063 Selects and text boxes had cut edges

- **Status:** fixed (`5eb040a`, 2026-12-19; the full fix is `d308115`: one `Field`, `Input`, `Select`, `Textarea` in `ui/src/core` with the lapis focus edge, used by every form from `3b26586` and `e94b6f6`)
- **Severity:** low
- **Found:** 2026-12-19, owner screenshots of the feedback note and the Settings model list; the
  Loops form had the same problem
- **Root cause:** the native select arrow drew over the select's right border; the note box had no
  style, and its focus outline was clipped by the row's opening animation (`overflow: hidden`);
  the Loops form labels did not use the shared `.field` style.
- **Fix:** one base style for every `select` and `textarea` in `styles.css`; animated chat rows keep
  6 px of room on each side; the Loops form uses `.field`.

### KA-064 Reply text flickers and jumps while it appears (priority)

- **Status:** fixed in `2fe16e1` (F-009, behind flag `streaming`; the fake typing is removed for everyone). `verified` after the owner's iPhone screen recording.
- **Severity:** high
- **Found:** 2026-12-19, owner on iPhone and desktop. While a reply types out, lines jump down,
  words hop between lines and the paragraph shifts sideways and up and down. It is hard on the eyes
  and can cause nausea. The Claude app shows new text a line at a time at the bottom, and the
  paragraph shifts once per new line.
- **Likely causes in Ka (from reading the code, not yet measured):**
  1. `useTypewriter` (`ui/src/features/chat/useTypewriter.ts`) reveals 2 characters every 24 ms,
     so a word grows letter by letter and jumps to the next line when it no longer fits.
  2. Each step re-parses the whole reply as Markdown (`Markdown.tsx`, about 40 times a second).
     Half-typed syntax (`**`, `-`, `#`, a code fence) flips between plain text and an element,
     so text moves sideways.
  3. `.md { text-wrap: pretty }` in `styles.css` re-balances the line breaks of the whole paragraph
     on every change, so lines that were already shown reflow.
  4. Two scroll mechanisms fight: a smooth `scrollTo` on each change (`ChatPage.tsx`) and an
     instant `scrollTop` from `followGrowth` (`follow.ts`), which gives vertical judder.
  5. The row's opening animation (`.reveal`, height 0fr to 1fr) runs while its text is growing.
- **What others found:**
  - Pace by words or lines, not characters, from a buffer at a steady rate (Vercel AI SDK
    `smoothStream`, word chunks by default; LibreChat smooth streaming).
  - Fade new words in with opacity only, which changes no layout; skip the fade inside code blocks
    and tables (LibreChat).
  - Hold back Markdown that is still ambiguous (an unclosed `*` or fence) until it completes, then
    render it as one element (Shopify Sidekick).
  - Freeze finished blocks and re-render only the last open block (block memoisation); append
    instead of re-rendering (Chrome's guidance for streamed LLM responses).
  - Keep containers from pushing content around while they grow (Smashing Magazine, "Designing
    Stable Interfaces For Streaming Content").
- **More from the 2026-12-20 research, by case:**
  - **A ready-made renderer:** Vercel's open-source Streamdown (React) completes unclosed bold,
    italic, links and code fences while streaming and memoises finished blocks, so unchanged blocks
    skip re-rendering. Compare it with fixing `Markdown.tsx` in place before choosing.
  - **Code blocks and tables:** hold a code block or table until it closes, or show it as a plain
    "streaming" block until then; keep copy buttons off until the reply ends (Streamdown
    `isAnimating`).
  - **Scrolling:** follow the end only while the reader is at the bottom; stop following the moment
    they scroll up, and never snap them back down (Smashing Magazine).
  - **Screen readers:** no `aria-live` on the growing reply, which makes readers stutter through
    every change; announce the finished reply once in the single live region, and mark the reply
    `aria-busy` while it streams (Smashing Magazine Nov 2026, MUI X Chat).
  - **Reduced motion:** with `prefers-reduced-motion: reduce`, no word fades or row animations.
  - **Not found:** how ChatGPT and Claude do it inside their own apps is not documented; the
    "one line at a time" behaviour seen in the Claude app is observation only.
- **Root cause found 2026-12-20:** Ka does not stream. The server sends the whole reply in one
  `answer` event and the UI fakes typing it (`useTypewriter.ts`), re-rendering all Markdown each
  tick. The owner chose real streaming as the fix: plan in `context/features.md` F-009.
- **Direction for the fix (to design later, not done):** reveal by whole words or lines from a
  buffer; render finished blocks once and only the last block per step; hold incomplete Markdown;
  apply `text-wrap: pretty` only after the reply is complete; one scroll mechanism that pins the end
  in a single `requestAnimationFrame` write, never smooth scroll while following; no height
  animation on a row whose text is still growing. Check against a screen recording on iPhone before
  and after.
- **Sources:** https://developer.chrome.com/docs/ai/render-llm-responses ;
  https://shopify.engineering/sidekicks-improved-streaming ;
  https://smashingmagazine.com/2026/05/designing-stable-interfaces-streaming-content/ ;
  https://ai-sdk.dev/docs/reference/ai-sdk-core/smooth-stream.md ;
  https://www.librechat.ai/docs/features/smooth_streaming ;
  https://vercel.com/changelog/introducing-streamdown ;
  https://smashingmagazine.com/2026/11/making-immersive-llm-chat-experiences-more-accessible/ ;
  https://mui.com/x/react-chat/accessibility/

### KA-066 A long search turn hits the 10-call limit and ends with no answer (priority)

- **Bucket:** Chat (agent loop)
- **Severity:** high
- **Status:** fixed (`d72dcc0`, 2026-12-20). `MAX_STEPS = 8` replies with tools, `MAX_CALLS_PER_STEP = 8`, then one final call with `tool_choice="none"`; its text is the answer. Review fixes: `ac6b11c` (the final call keeps the tool specs; skipped calls send no `tool_result`), `2b44b87` (the final call follows the 8th step directly, no 9th call with tools).
- **Evidence:** conversation `C-20261219-9f4739450e377b34`, messages 400-415. The owner asked for recent local coding models with benchmarks. The model searched 4 times (401), then asked for 4 page reads and 4 more searches in one reply (406). Calls 9 and 10 ran; calls 11 and 12 got `step limit reached` (413-414), and the turn ended with the canned text "Stopped after 10 tool calls without an answer" (415). Ten tool results were already in the history, but the model never got to read them and answer.
- **Cause:** `server/agent/core/loop.py` counts single tool calls (`MAX_TOOL_CALLS = 10`), not model steps, so one wide parallel reply spends most of the budget. When the budget runs out, the loop stops at once and writes a canned message instead of giving the model one last call to answer from what it gathered.
- **Direction for the fix:**
  - Budget model steps (rounds of tool calls), not single calls, with a separate cap on calls in one reply, so parallel searches stay cheap.
  - When the budget is spent, make one final model call with no tools offered and a short note that the tool budget is used, so the model answers from the results it has (the common "final answer step" pattern in agent frameworks).
  - Keep a hard stop for runaway loops (a reply that still asks for tools on the final call gets the canned stop text).
  - Update `context/flows/agent-core/` (summary, failure cases) in the same commit.
- **Not verified:** the final call with `tool_choice="none"` and a tool history has not been tried on the real chat models (OpenRouter to OpenAI, Anthropic, Gemini, GLM) or on Ollama. See KA-068.

### KA-069 Loops page times go stale and a reset run loses its busy state

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-19, review of Task 7 of the UI core branch.
- **Evidence:** `ui/src/features/loops/LoopsPage.tsx` keeps `now` from the first render
  (`useState(() => new Date())`), so "next run in 5 min" never moves while the page stays open.
  `TaskRow.tsx` calls `reset()` on all three mutations when a row opens; resetting one that is
  still running drops its busy ring although the request is in flight. An older failure message
  can also stay after a newer action on the same row succeeds.
- **Fix idea:** tick `now` once a minute; reset only settled mutations; clear the row error on
  each new success.

### KA-079 The sidebar chat list does not follow the chat open on the main screen

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-21, owner report from the phone.
- **Evidence:** owner report: the chats in the side panel are not updated to match the chat
  opened on the main screen. Not yet reproduced; no conversation id.
- **Root cause (likely, from the code):** `ui/src/app/Sidebar.tsx:64` reads the list from the
  `keys.conversations` query, and the only refresh is in `ui/src/features/chat/ChatPage.tsx:202`,
  on the stream's `done` event. A new chat changes the URL to `/chat/<id>` on the `conversation`
  event (line 201), so the panel neither lists nor highlights it (`aria-current`, line 93) until
  the reply finishes, and never if the turn stops or fails. Chats made on another device appear
  only when the query refetches.
- **Fix idea:** refresh (or add the row to) `keys.conversations` on the `conversation` event and
  on `stopped` and `error` as well as `done`; check that the open chat is highlighted when it is
  opened from a link, the history or another device. Reproduce on the phone first, and add a
  `Shell` test for a new chat appearing and being highlighted before its reply ends.
- **Related:** KA-062.

## Security

Found by the 2026-12-15 audit before a public deploy: a throwaway server with empty data was
attacked live, and three reviewers read the code. Fixes are on branch `security-fixes`.

### KA-030 Anyone could sign up and no account could be removed

- **Status:** fixed (`afa7c0c`)
- **Severity:** critical
- **Evidence:** `POST /api/auth/signup` had no switch; a second and third account were created
  from new addresses. `ka users` had only `list` and `reset-password`.
- **Fix:** sign-up is open only while no account exists, or with flag `open_signup`;
  `/api/auth/status` returns `signup` and the UI hides Create account. `ka users delete USERNAME`
  removes the account, its sessions and its database rows.

### KA-031 One small PDF or zip could exhaust the server's memory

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

### KA-032 Loop interval floor and active-loop cap could be bypassed

- **Status:** fixed (`afa7c0c`)
- **Severity:** high
- **Evidence:** trigger `{"type": "folder", "minutes": 1}` was accepted and ran every minute;
  pausing 10 loops, adding 10 and resuming gave 20 active. `loops_schedule_task` had no cap.
- **Fix:** agent loops take only `interval` (15 minutes at least) or `cron`; `TaskStore.add`
  and `set_status("active")` enforce 10 active and 30 in all. Rechecked live: both refused.

### KA-033 No spend cap on model calls per account

- **Status:** fixed (`afa7c0c`)
- **Severity:** high
- **Evidence:** 40 chat requests in 0.7 s were all accepted; the only limit was 2 turns at once.
  No `max_tokens`. The loop $0.50 cap is inert without `prices`, since OpenAI reports no cost.
- **Fix:** `daily_model_calls` (default 500) per account per day across chat, summariser,
  loops, intake and suggestions (`server/usage.py`, table `model_usage`); `max_output_tokens`
  (default 8000) on every call.
- **Not done:** nightly extraction is not counted; history is not truncated. The
  `max_completion_tokens` name is not yet checked against the live OpenAI API.

## UI

### KA-065 Cards, rows and loading states looked different on every page

- **Status:** fixed (core `d308115`, `1577412`; pages `4a3438d`, `d620a96`, `0412b4e`, `3b26586`, `e94b6f6`; checks `b26945d`; 2026-12-19 to 20)
- **Severity:** medium
- **Found:** 2026-12-19, owner review of the app page by page: cards with and without borders,
  three radii for the same kind of box, spinners and "Loading..." text in different places, and
  Settings, Activity, Pending and Loops each styling their own rows.
- **Root cause:** each page had its own CSS and markup for cards, rows, buttons, fields and loading,
  copied and drifted over time.
- **Fix:** one set of shared components in `ui/src/core` (`c-` classes, tokens in `tokens.css`) that
  every page builds from, one loading rule per situation (L1 to L4), and a living sheet
  (`context/design/components.html`) that `ui/src/core/sheet.test.ts` keeps in step, including a
  check that no CSS rule is left without a user. Rules: `context/design/index.md`.

### KA-073 Two hard-coded radii and a faint focus ring on a checked Checkbox

- **Status:** open
- **Severity:** low
- **Found:** 2026-12-19, reviews of Tasks 3 and 4 of the UI core branch.
- **Evidence:** `ui/src/core/base.css:13` gives `select, textarea` `border-radius: 10px` and
  `ui/src/app/shell.css:40` gives the Sidebar badge `border-radius: 10px`, instead of the radius
  tokens. The focus ring on a checked **Checkbox** sits on the lapis fill and is hard to see.
- **Fix idea:** use `--r-tile` (or the pill radius) for both; give the checked Checkbox a ring
  colour that contrasts with lapis. Update `context/design/components.html` and retake shots.
- **Related:** KA-065.

### KA-078 Reply tables on a phone break words mid-word, one or two letters per line

- **Status:** open
- **Severity:** medium
- **Found:** 2026-12-21, owner screenshot from the iPhone.
- **Evidence:** `C-20261221-f618769d8e03d9e2` msg 497, a four-column price table (Store, Size and
  flavour, Price, Price per kg). On the phone the cells wrap inside words: "Cost / co / Sam / e- /
  Day", "Pric / e / per / kg", "$41 / .19", "Ab / out / $4 / 3.5 / 2". The table never scrolls
  sideways, so the narrow columns stay unreadable. Text columns such as "Size and flavour" are
  right-aligned like numbers.
- **Root cause:** `ui/src/styles.css:57` gives `.md` `overflow-wrap: anywhere`, which the table
  cells inherit. With `anywhere`, a cell's smallest width is one character, so the auto table
  layout in `.md table` (`width: 100%; min-width: 320px`, line 70) squeezes the columns to fit
  the screen instead of growing and letting `.tablewrap` scroll. Line 72 right-aligns every
  column after the first, whatever it holds.
- **Fix idea:** in table cells, set `overflow-wrap: normal` and keep numbers and short values on
  one line (`white-space: nowrap` for numeric cells); let the table be `width: max-content;
  min-width: 100%` so `.tablewrap` scrolls sideways on a narrow screen. Right-align only columns
  whose cells are numbers (the Markdown renderer can mark them). Check on a 375 px viewport and
  update `context/design/components.html` if the table moves into core.
- **Related:** KA-064, KA-073.
