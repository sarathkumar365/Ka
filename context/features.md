# Feature backlog

Capabilities a normal chat assistant (ChatGPT, Claude, Gemini) has that Ka lacks, logged 2026-12-17
after the owner used Ka on the phone and hit missing image and file upload. Bugs go in
`issues/tracker.md`; this file is for new capabilities.

Status: `todo`, `needs-design`, `in-progress`, `parked` (agreed, set aside on purpose), `done`. Any agent that builds one updates its status
and adds the commit. Each one goes behind a flag in `config.yaml`, default off, until stable.

| ID | Feature | Status | Priority |
|---|---|---|---|
| F-001 | Image upload in chat | in-progress | 1 |
| F-002 | File upload and reading in chat (PDF, Word, spreadsheets) | in-progress | 1 |
| F-003 | Chat basics: copy, edit and resend, regenerate, search past chats | in-progress | 2 |
| F-004 | Code execution (maths, data, charts) | needs-design | 3 |
| F-005 | Calendar and reminders | needs-design | 3 |
| F-006 | Spoken replies (text to speech) | todo | 4 |
| F-007 | Reasoning with tools, kept across the tool loop | done | 1 |
| F-008 | The thinking shown live while the model works | parked | 3 |
| F-009 | Streaming replies: text appears as the model writes it (fixes KA-064 at the root) | in-progress | 1 |
| F-010 | Autonomous Ka: full capability, given a goal it works on its own until done (long-horizon autonomy) | needs-design | 2, after the memory redesign |
| F-011 | Memory redesign: small pinned core in the prompt, everything else found by hybrid search in Postgres | needs-design | 1 |

---

### F-001 Image upload in chat

- **Status:** in-progress. Built behind flag `attachments` on branch `worktree-attachments` (commits
  88bedbc to the Task 8 docs commit); flow doc `flows/attachments/index.md`. Done after the owner's
  iPhone check (spec success bar). First real use on 17 Dec found KA-046 to KA-053 (paste, drag and
  drop, reopened chats, phone formats, the turn claim); fixed on branch `worktree-turns`.
- **What:** attach a photo or screenshot in the composer (camera or library on the phone); the
  chat model sees it with the message.
- **Notes:**
  - The current chat model (GPT-6.1 Terra) takes images. Every model in the chat category,
    fallbacks included, must take images too, or the turn must say plainly that the fallback
    cannot see it. GLM is text-only.
  - iPhone photos arrive as HEIC: convert to JPEG on the server. Cap size and resize long sides.
  - Image text is untrusted content, like web pages: mark the turn as having read outside text
    so the existing guards apply (`server/agent/context.py`).
  - Store images with the conversation so a reopened chat still shows them; decide retention.
- **Open questions:** where images are stored (local disk vs data repo, which is public-safe only
  if images never go there); whether the nightly extraction ever sees images (default: no).

### F-002 File upload and reading in chat

- **Status:** in-progress, with F-001 (same flag, branch and flow doc).
- **What:** attach PDF, Word, OpenDocument or spreadsheet files in the composer and ask about
  them.
- **Reuse:** `server/intake/readers.py` (`read_document`, `SUPPORTED`) and `server/sandbox.py`
  already read documents safely with size, page and time caps for onboarding intake.
- **Design (agreed earlier):** small files go into the turn whole; large files get a short map
  (title, sections, page count) plus two tools, `read_file` (by page or section) and
  `search_file` (keyword), with size caps on each result. Scanned PDFs need OCR or are sent as
  images to a vision model.
- **Notes:** file text is untrusted content. Spreadsheets need a table reader (first rows plus
  column summary), not raw text. Bank statements are ordinary attachments (owner decision
  2026-12-17): read in chat like any file; one that the finance parser recognises marks the chat
  private. Importing into the finance records stays a separate step.
- **Design and plan:** `docs/superpowers/specs/2026-12-17-attachments-design.md`,
  `docs/superpowers/plans/2026-12-17-attachments.md` (F-001 and F-002 together).

### F-003 Chat basics

- **Status:** in-progress (copy and edit done; regenerate and search to come)
- **What:** copy a reply; edit a sent message and resend (drops the turns after it); regenerate
  the last reply; search past chats from the sidebar. Stopping a reply mid-way already exists
  (`AbortController` in `ui/src/features/chat/ChatPage.tsx`); check it on the phone.
- **Notes:** edit and regenerate must not repeat a write that was already approved or applied;
  replay only read-only steps.

### F-004 Code execution

- **Status:** needs-design (owner to design later)
- **What:** run code for maths, data analysis and charts.
- **Design questions:** sandbox (container or `server/sandbox.py`-style child process, no network,
  CPU, memory and time caps), languages (Python only to start), how files and charts come back,
  and whether finance data may be passed in.

### F-005 Calendar and reminders

- **Status:** needs-design (owner to design later)
- **What:** read the owner's calendar, create events and reminders.
- **Design questions:** which calendar (Google is already connected for Drive and Sheets),
  writes go through the approval card, how this relates to loops.

### F-006 Spoken replies

- **Status:** todo, after F-001 to F-003
- **What:** read replies aloud. Dictation already exists (`server/voice/*`).
- **Notes:** a native iOS app was discussed and parked until Ka is in daily use.

### F-007 Reasoning with tools, kept across the tool loop

- **Status:** done on branch `model-picker` (send-back `cf22332`, `6990c58`; per-chat thinking
  level in the picker `84965c9` to `89b9ccc`); flow doc `flows/models/index.md`. Split on
  2026-12-18: the live display moved to F-008. Not yet seen working in a live chat: two Task 9
  live checks (no field sent, then `medium` asked by name after `ac87fe6`) got no thinking back
  from terra on short tool steps (KA-055).
- **What was built (OpenRouter chat completions, not the Responses API):**
  - Each reply's `reasoning_details` and answering `model` are stored with the assistant message
    and sent back unchanged on the next call of the loop, to the same model only; a fallback's
    thinking never goes to the primary (`flows/models/send-back.md`).
  - A provider 400 on thinking from history is retried once without it.
  - Thinking level per chat from OpenRouter's model records, with an output budget per level
    (`flows/models/choice.md`, `flows/models/picker.md`). Traces get `reasoning_tokens` only.
- **Still open:** the Responses API adapter for `provider: openai` (KA-034).
- **Provider background (checked 2026-12-17):** OpenAI reasoning items, Anthropic signed thinking
  blocks and Gemini thought signatures all must go back unchanged in the next request of the same
  loop, to the model that made them; the readable summary is for display, not what is sent back.
- **Check:** rerun the KA-026 and KA-029 chats with thinking off and on, several runs each.
- **Related:** KA-034, KA-055, KA-026, KA-029, F-008.

### F-008 The thinking shown live while the model works

- **Status:** parked (owner, 2026-12-18): the picker and send-back shipped first; thinking
  content never goes to the UI or to traces until this is designed.
- **What:** stream a short readable summary of the model's thinking as its own event kind and
  show it in the thinking area (`ChatPage.tsx` phase `thinking`; `ToolLine.tsx` already shows tool
  steps). The summary is for display only; the opaque `reasoning_details` stay what is sent back.
- **Notes:** OpenRouter returns summaries as `reasoning.summary` blocks inside `reasoning_details`
  for some models; check current docs when building. Needs a flag, default off.
- **Related:** F-007.

### F-009 Streaming replies: text appears as the model writes it

- **Status:** in-progress (built 2026-12-20 on branch `worktree-streaming`, commits `2caac84`..`2fe16e1`).
  Behind flag `streaming`, default off, until checked on the iPhone. The fake typing is gone for
  everyone: with the flag off the reply shows at once. Checked live on a throwaway copy
  (OpenRouter, GPT-6.1 Terra): real deltas, no sideways jumps, reload matches, thinking blocks
  stored in the same shape streamed or whole (OpenAI encrypted, GLM text). Still to check: the
  iPhone screen recording, and Anthropic thinking blocks (Sonnet did not think in the check).
- **Why:** today no reply streams. The adapter waits for the whole reply, the loop sends one
  `answer` event, and the UI fakes typing it 2 characters every 24 ms (`useTypewriter.ts`),
  re-parsing all Markdown each tick. That fake animation is the root of the flicker in KA-064.
  Streaming removes the fake and shows the first words in about a second.

#### Flow today (read before changing it)

1. `server/agent/core/loop.py` `run_loop`: `adapter.complete()` returns a whole `Reply`; no tool
   calls means one `Event("answer", {text, message_id})`. `_final` (8-step budget) does the same.
2. Adapter wrappers, outermost first: `limited` (`server/usage.py` `DailyLimitAdapter`),
   `TracedAdapter` (`server/tracing.py`), `FallbackAdapter` (`adapters/fallback.py`), then
   `OpenAICompatAdapter` (`adapters/openai_compat.py`), which retries, strips refused
   `reasoning_details`, and refuses a reply cut off at the output limit. Loops also wrap with
   `BudgetAdapter` (`server/loops/runner.py`).
3. `server/api/chat.py` `work()`: the turn runs in a thread; `on_event` puts events on a queue that
   leaves as server-sent events (`conversation`, `tool_call`, `tool_result`, `approval`, `answer`,
   `stopped`, `error`, `done`).
4. `ui/src/lib/stream.ts` `toEvent` maps them; `ui/src/features/chat/state.ts` `reduce` adds a
   finished assistant item on `answer` (phase `answering`), and `done` sets `idle`.
5. `ChatPage.tsx`: the `live` ref plus `useTypewriter` animate the last reply; `.reveal` animates
   the row height at the same time; three scroll writers (the smooth `toEnd` effect,
   `onAnimationEnd`, and `followGrowth` in `follow.ts`) fight.

#### Server

1. **Adapter protocol** (`core/types.py`): `complete(messages, tools, tool_choice=None,
   on_text=None)`. With `on_text` set, the adapter streams and calls it with each new piece of
   answer text; it still returns the same whole `Reply`. Without it, nothing changes (loops,
   extraction, summaries and evals keep the whole-reply path).
2. **`OpenAICompatAdapter`**: with `on_text`, call with `stream=True` and
   `stream_options={"include_usage": True}`. Assemble the `Reply` from the chunks: content deltas,
   tool-call deltas joined by `index` (id, name, arguments arrive in pieces), `reasoning_details`
   deltas (OpenRouter streams them; keep them whole and unchanged for the send-back, F-007),
   `finish_reason`, usage from the last chunk, and the answering model. Check each of these
   against the current OpenAI and OpenRouter streaming docs before writing; do not guess field
   names.
   - Retries and the `reasoning_effort` / `reasoning_details` re-tries stay as they are, but only
     while no text has been passed to `on_text`. Once text is out, a failure raises
     `AdapterError` (no silent restart that would show the text twice).
   - `finish_reason == "length"` still raises; the UI must drop the partial text (below).
3. **Wrappers pass `on_text` through.** `DailyLimitAdapter`, `TracedAdapter` (span still records
   the whole reply at the end), `BudgetAdapter`, `FallbackAdapter`. Fallback switches to the
   backup only if the primary sent no text yet; after that it raises.
   `FakeAdapter` gains a streaming mode that sends its text in small pieces, for tests.
4. **Loop** (`run_loop` and `_final`): pass an `on_text` that emits `Event("delta", {"text"})`.
   When the step ends:
   - no tool calls: emit `answer` as today. Its full text is the truth and replaces what the
     deltas built up.
   - tool calls: emit `Event("draft_end")`; the text streamed in that step was a lead-in
     ("Let me check..."), not the answer (it is already saved with the tool calls).
5. **Chat API** (`server/api/chat.py`): forward `delta` and `draft_end` like other events. Join
   deltas in the queue so the browser gets at most about 20 a second.
6. **Stop and errors:** if the stream is cancelled or fails after text went out, save the partial
   text as the assistant message with a "stopped" note, so a reopened chat matches what was seen.
7. **Guardrails:** no guardrail check runs in code today (KA-020 only plans one). With streaming,
   a check can only run after the text is shown. When it is built, it checks the finished reply
   and, on a violation, sends a `replace` event with the corrected text, which is what gets saved.
   Record this trade-off in `context/decisions.md`.

#### Browser

1. **`stream.ts`**: map `delta`, `draft_end` and later `replace`.
2. **`state.ts`**: the assistant item gets `status: 'arriving' | 'done' | 'stopped'`, the one
   source of truth for whether Ka is still writing. `delta` appends to the arriving item (making
   it if none); `answer` sets the final text, `messageId` and `done`; `draft_end` moves the
   arriving text into the turn's activity row as a step note; `error` or a stop marks it
   `stopped` and keeps the text; a reply cut off at the limit drops the partial text. The busy
   state, the ring and the status line read this status, not a timer. Remove the `live` ref and
   the `animate` prop.
3. **Delete `useTypewriter.ts`.** Pace by words instead: a small hook shows the received text one
   word at a time on `requestAnimationFrame`, speeding up when far behind so it never lags the
   model by more than about a second. No pacing with reduced motion.
4. **Markdown while arriving** (`Markdown.tsx`): split the text into blocks; finished blocks render
   once (memoised by their text), only the last open block re-renders. Hold back a code block or
   table until it closes (show it as plain text until then) and close unfinished `**`, `*`, `` ` ``
   and links before rendering. Two ways, decide by checking first:
   - **Streamdown** (Vercel, open source): check its npm weekly downloads, licence, last release
     and open security issues. If used, keep Ka's rules: no raw HTML, no images (an image URL can
     send data out), links open in a new tab with `noopener`, and copy buttons off until `done`.
   - **In house**: split blocks with the remark parser already installed and render each block
     with the existing `react-markdown` setup. No new dependency.
5. **Layout**: no height animation (`.reveal`) on an assistant row; it fades in once (opacity
   only). `text-wrap: pretty` applies only when the reply is `done`. Copy, feedback and edit show
   only when `done`.
6. **One scroll owner** (`follow.ts`): one controller makes every scroll write, at most once per
   frame, with no smooth scrolling while following; it follows only while the reader is at the
   bottom and stops the moment they scroll up. Remove the `toEnd` effect and the
   `onAnimationEnd` scroll. A newly opened chat starts at its end through the same controller.
7. **Screen readers**: `aria-busy` on the reply while it arrives; the existing status line says once
   that Ka replied. No `aria-live` on the growing text.

#### Tests (few, per AGENTS.md)

- Adapter: a reply whose tool-call arguments and text arrive across many chunks assembles into
  the same `Reply` as the non-streamed call; usage is read from the last chunk.
- Fallback: no switch to the backup after text went out.
- Loop: the deltas joined equal the `answer` text; a step with tool calls ends with `draft_end`.
- Reducer: `delta`, `answer`, `draft_end`, stop.
- Scroll controller: follows at the bottom, stops when scrolled up.

#### Done when

- KA-064 checked on a screen recording on the iPhone and the desktop, before and after: no
  sideways or vertical jumps while a reply arrives, including a reply with a list, a table and a
  code block.
- `context/flows/chat/index.md` ("Answer arrives whole") and the agent-core flow docs describe the
  new flow; KA-064 is set to fixed with the commit.

#### Later, not in this feature

- F-008 (thinking shown live) can reuse the same stream for reasoning summaries.

### F-010 Autonomous Ka: full capability, given a goal it works on its own until done

- **Status:** needs-design. A large feature, not a task: it is built in milestones, each usable on its
  own. Owner decision 2027-01-02: build it after the memory redesign, because a long task needs
  reliable memory to stay on track.
- **What this is (owner, 2027-01-02):** not a "background task" feature. The aim is a fully capable,
  autonomous Ka: it can use everything a person at a computer can (files, code, a browser, the
  owner's apps and the machine itself, all inside set limits), decides its own steps toward a goal,
  and keeps going without the owner until the goal is met. Running unattended is one part of that,
  not the point of it.
- **End goal:** the owner gives Ka a goal in plain words from the phone ("find ten AI engineering
  roles in Toronto that match my experience, draft a tailored resume for the best three, and tell me
  when they are ready"), closes the app, and comes back to a finished result. Ka plans the work,
  works for minutes or hours across many steps, survives a restart, asks only when it must (an
  approval, a real ambiguity), reports progress on demand, and ends with a clear summary of what it
  did, what it produced, and what it could not do. Nothing risky happens without the owner's yes.

#### Why today's Ka cannot do this

- **A chat turn lives only while the browser is connected**, and the loop stops after `MAX_STEPS`
  (8) tool steps (`server/agent/core/loop.py`). Closing the app ends the work.
- **Loops run without the owner, but only on a fixed brief and tight limits** (`RunLimits`:
  300 seconds, 20 model calls, 30 tool calls, $0.50 in `server/loops/tasks.py`); they are scheduled
  jobs, not goals started from chat.
- **No saved plan or progress**: nothing records "step 4 of 9 done", so a crash or restart loses the
  work.
- **No way to reach the owner** except a pending card they have to go and look for (no push).
- **Context grows without limit** over a long run; there is no clearing or summarising of old tool
  results.
- **Few hands**: no code execution (F-004), no browser, no file output such as a PDF resume.

#### What it needs (industry patterns: durable agent runs, computer use, long-horizon planning)

1. **Task runs as durable jobs.** A task is a database row (goal, status, plan, budget, owner), run by
   a worker outside the request, so it keeps going when the app is closed and resumes after a
   restart from its last saved step. Start, pause, resume and cancel from chat and from a Tasks page.
2. **Plan and progress, saved.** Ka writes a plan as a checklist, updates it as it works, and saves
   each step's outcome, so progress is visible and a resumed run knows where it was. The plan is
   re-read and revised when a step fails or new facts arrive.
3. **Budgets instead of a fixed step cap.** Per task: time, model calls, tool calls and cost, set when
   the task starts (with sensible defaults), checked every step, with a warning near the limit and a
   clean stop that reports what was done.
4. **Approvals that wait without holding a thread.** A risky step becomes a card; the run is saved as
   "waiting for approval" and resumes when the owner answers (the paused-turn design discussed for
   many users, see chat flow "Why this way").
5. **Reaching the owner.** Push notification (web push for the home-screen app) when a task finishes,
   fails, or needs an approval or an answer. A short progress summary on request ("how is the job
   search going?").
6. **Long-run context management.** Clear old tool results and keep a running summary plus the plan,
   so hour-long runs stay inside the context window and the cache stays warm; notes and results are
   saved to files or memory, never lost (the Manus "restorable compression" rule).
7. **Full capability (the hands).** Sandboxed code execution (F-004); a browser it drives for pages
   that need clicking and forms; file output into one folder (PDF or Word from a template); acting on
   the host machine inside one allowed folder (download, organise, convert files); and the owner's
   connected apps. Each is a tool with the existing safe or risky labels, so new power never skips
   approval.
8. **Safety for unattended work.** The same taint rules as chat (outside text blocks risky and memory
   tools), no money movement or sending messages without approval, a kill switch, and a full
   activity log and trace of every step.
9. **Honest ending.** A final report: result, files produced, steps taken, cost, and anything skipped
   or failed, with links.

#### Milestones

1. **Run a chat goal in the background**: durable task row, worker, saved plan and progress, budgets,
   Tasks page, resume after restart. No new tools.
2. **Approvals and push**: waiting-for-approval state without a thread, web push notifications,
   progress on request.
3. **Long runs**: context clearing and running summary; evals on multi-hour tasks.
4. **Full capability**: file output (resume PDF), code execution, acting on the host machine in one
   folder, then a browser, then connected apps.

#### Done when

- The end-goal job-search task above runs start to finish with the app closed, survives a server
  restart midway, asks for approval before anything risky, sends a push when done, and its final
  report matches what actually happened.
- Evals cover: a task resumed after a restart, a task stopped by its budget, a task that needs an
  approval, and a task where a step fails and the plan is revised. Each runs several times.

#### Depends on

- The memory redesign (in design), F-004 code execution, and the job-search workflow as the first
  real task.

### F-011 Memory redesign

- **Status:** needs-design. Decisions below were made with the owner on 2027-01-02; the detailed
  design (tables, evals) is still to do. Build before F-010.
- **Fixes:** KA-028 (imported rules on every reply), KA-025 (memory taken for a guardrail), KA-023
  (guessed topic names), KA-081 (no Memory page), and the performance limits found in the code
  (the whole data repo re-read on every access, a full repo copy and git commit on every save, one git
  lock for all accounts, a prompt that grows without a cap). KA-074 (extraction prompt) rides along.

#### Root cause (first principles)

Ka treats all memory as one pile: facts about the owner, preferences for how Ka talks, and Ka's own
rules are stored, loaded and found the same way, and found only by exact topic name.

#### Decided

1. **Two fixed layers in the system prompt, ordered for the provider's cache** (stable first, changing
   last): app rules and guardrails (same for every user, rarely change), then the user's own
   preferences, then a few pinned basics (name, role, location, current focus), then the date and
   anything for this chat, then the conversation. Guardrails and memory live in separate sections.
2. **Everything else is not in the prompt.** It is found when needed by one memory search tool, using
   keyword search plus vector search (hybrid), top few current results with dates, with a minimum
   score tuned by evals. The prompt tells Ka to search before saying it does not know something about
   the owner. No separate tool per memory type (rejected as over-engineering).
3. **Storage moves to Postgres.** One memory table: each row has the text, the user id, a type (fact,
   preference, rule), a scope (default everywhere; e.g. voice, work, a toolkit), pinned or not, the
   date it became true, and its embedding. Old facts are marked replaced, never deleted (kept as today).
4. **One database:** SQLite is replaced by Postgres for everything, not run beside it.
5. **Writing:** before saving, search the user's similar memories; a small model decides add, replace
   or skip. Replaced rows keep their date. Runs in the background so chat never waits. Per-user, so it
   scales to many users (one cheap call per save, not per message).
6. **Kept as today:** pinned core topics, `replaced_by` history, approval for inferred memories,
   safety blocks after outside text.
7. **Imported memories** (from other assistants) are searchable but never pinned automatically.
8. **The owner's current 17 memories are not copied over;** the owner will go through a new onboarding
   to fill the table and test onboarding.

#### Task order

0. Memory evals from the owner's own chats (recall of the right memory, updates, not-found), run
   several times, to measure before and after.
1. Move all of SQLite to Postgres, nothing else changing; everything still passes.
2. Build the memory table with keyword search, then add vector search; new onboarding fills it.
3. Writing step: similar-memory check, then add, replace or skip.
4. Reading step: the search tool, top results, minimum score, the "search before saying you don't
   know" rule, and the new prompt order.
5. Memory page: see, edit and delete memories (KA-081).
6. Rerun the evals and compare.

#### Open

- Detailed table design and the eval set.
- Which embedding model, and whether embeddings run locally.

#### Research behind it (2027-01-02)

Letta (small capped always-on block plus searchable archive, Postgres and pgvector), Mem0 (extract
then add, update, delete; later ADD-only with ranking at read time), Zep and Graphiti (facts with
dates), ChatGPT (saved memories plus a changing chat-history summary), Claude's file memory tool,
Meta Muse and OpenClaw (small index file loaded, the rest searched; OpenClaw keeps imports searchable
but never auto-loaded), Manus (file system as memory, stable prompt start for the cache), Anthropic's
memory research (small memory beat large stale memory; offline "dreaming" cleanup), and a Redis
practitioner test (ranked facts with ids fixed stale answers; raw transcripts remain the ground truth;
automatic cleanup deleted real records).
