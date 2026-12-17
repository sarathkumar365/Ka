# Feature backlog

Capabilities a normal chat assistant (ChatGPT, Claude, Gemini) has that Ka lacks, logged 2026-12-17
after the owner used Ka on the phone and hit missing image and file upload. Bugs go in
`issues/tracker.md`; this file is for new capabilities.

Status: `todo`, `needs-design`, `in-progress`, `done`. Any agent that builds one updates its status
and adds the commit. Each one goes behind a flag in `config.yaml`, default off, until stable.

| ID | Feature | Status | Priority |
|---|---|---|---|
| F-001 | Image upload in chat | todo | 1 |
| F-002 | File upload and reading in chat (PDF, Word, spreadsheets) | todo | 1 |
| F-003 | Chat basics: copy, edit and resend, regenerate, search past chats | todo | 2 |
| F-004 | Code execution (maths, data, charts) | needs-design | 3 |
| F-005 | Calendar and reminders | needs-design | 3 |
| F-006 | Spoken replies (text to speech) | todo | 4 |

---

### F-001 Image upload in chat

- **Status:** todo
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

- **Status:** todo
- **What:** attach PDF, Word, OpenDocument or spreadsheet files in the composer and ask about
  them.
- **Reuse:** `server/intake/readers.py` (`read_document`, `SUPPORTED`) and `server/sandbox.py`
  already read documents safely with size, page and time caps for onboarding intake.
- **Design (agreed earlier):** small files go into the turn whole; large files get a short map
  (title, sections, page count) plus two tools, `read_file` (by page or section) and
  `search_file` (keyword), with size caps on each result. Scanned PDFs need OCR or are sent as
  images to a vision model.
- **Notes:** file text is untrusted content. Spreadsheets need a table reader (first rows plus
  column summary), not raw text. Bank statements keep going through the finance import, not
  chat reading.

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
