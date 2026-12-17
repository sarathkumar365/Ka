# Feature backlog

Capabilities a normal chat assistant (ChatGPT, Claude, Gemini) has that Ka lacks, logged 2026-12-17
after the owner used Ka on the phone and hit missing image and file upload. Bugs go in
`issues/tracker.md`; this file is for new capabilities.

Status: `todo`, `needs-design`, `in-progress`, `done`. Any agent that builds one updates its status
and adds the commit. Each one goes behind a flag in `config.yaml`, default off, until stable.

| ID | Feature | Status | Priority |
|---|---|---|---|
| F-001 | Image upload in chat | in-progress | 1 |
| F-002 | File upload and reading in chat (PDF, Word, spreadsheets) | in-progress | 1 |
| F-003 | Chat basics: copy, edit and resend, regenerate, search past chats | todo | 2 |
| F-004 | Code execution (maths, data, charts) | needs-design | 3 |
| F-005 | Calendar and reminders | needs-design | 3 |
| F-006 | Spoken replies (text to speech) | todo | 4 |
| F-007 | Reasoning with tools, kept across the tool loop, with the thinking shown live | todo | 1 |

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

- **Status:** todo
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

### F-007 Reasoning with tools, kept across the tool loop, with the thinking shown live

- **Status:** todo
- **Why:** chat runs with reasoning off (KA-034), so the model never thinks before it answers or
  picks a tool. Normal assistants think, call a tool, read the result, think again, and show a
  short summary of that thinking while they work.
- **How the big providers do it (checked 2026-12-17; verify against current docs when building):**
  - Each model call is one request and one response. The loop is the app calling the model again
    with everything so far, after each tool call. The model remembers nothing between calls.
  - The reasoning is returned with each response in a protected form and must be sent back
    unchanged in the next request of the same loop, or the model loses its earlier thinking.
    OpenAI: reasoning items (encrypted content) in the Responses API. Anthropic: thinking blocks
    with a `signature`. Gemini: thought signatures on function calls (a missing one can return 400).
  - The readable summary of the reasoning is streamed for display; it is not what is sent back.
  - Reasoning items only work with the model that made them: when a fallback model takes over
    mid-loop, drop them rather than send them to another provider.
- **Build:**
  1. A Responses API adapter for the `openai` provider (the KA-034 fix idea), with a thin
     translation layer so the agent loop keeps one message format.
  2. Keep each response's reasoning item with the turn in `server/store/db.py` and send it back on
     every call in the same tool loop. Do not store or replay it across providers.
  3. Stream the reasoning summary to the UI as its own event kind and show it in the thinking
     area (`ChatPage.tsx` phase `thinking`, `ToolLine.tsx` already shows tool steps).
  4. Reasoning effort per model category in `config.yaml` (chat medium; deep reasoning high).
- **Check:** rerun the KA-026 and KA-029 chats with reasoning off and on, several runs each, and
  compare before marking done.
- **Related:** KA-034, KA-026, KA-029.
