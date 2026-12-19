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
