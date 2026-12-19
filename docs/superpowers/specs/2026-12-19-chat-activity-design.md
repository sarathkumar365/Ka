# Chat activity row, one loading ring, code copy, central UI strings

Approved by the owner in chat on 2026-12-19 (screenshot of a turn with 12 tool rows).

## Why

A turn that uses many tools fills the chat with one row per step ("Used web_search" ×4,
"Used fetch_page" ×3). The status ("Thinking") sits inside the input box and changes text mid-turn.
The ring is a separate row that floats down as steps arrive, and lands on top of the first step.
Code blocks in replies have no copy button. Visible text is spread across components.

## What changes

1. **One activity row per turn**, right after the person's message. It holds every tool step of the
   turn, and any text the model wrote between steps, in order. Collapsed by default; a click opens
   the list, and each step still opens to its details (`ToolLine`). While the turn runs, the row
   shows the ring and the current step ("Searching the web"). When done: a summary of the distinct
   steps and their count, e.g. "Searched the web, read a page · 7 steps".
2. **The ring is the signature ring everywhere** (the wobbly ring with an arc running on its
   stroke, `ThinkingRing`). It sits inside the activity row, inline, so it cannot float or overlap.
   Before the first step, the activity row shows the ring with "Thinking". Every other loading spot
   in the app uses the same component.
3. **The input box is not a status line.** While Ka works it shows "Reply or ask something else",
   disabled. Dictation keeps its own states (Listening, Transcribing). The Ka entity stays docked
   and still while Ka works.
4. **Copy on code blocks.** A fenced code block in a reply gets a copy button in its corner, using
   the same copy logic as the reply copy (`copyText`, Copied state, generic error on failure).
5. **One place for chat strings.** `ui/src/lib/strings.ts` holds tool labels (running and done
   forms, one entry per tool), status lines, button labels and the activity summary wording. Chat
   components import from it; no label maps stay in components.

Approvals and notices stay where they occur in the turn. The server and saved messages do not change.

## Approaches

- **Group at render time (picked).** Fold a turn's tool and between-step text items into one row
  when drawing. Saved chats and live chats look the same with no data change.
- Change the reducer to build groups. Rejected: history loading and live events would each need
  to build them; two code paths for one look.
- Keep separate rows but hide all but the last. Rejected: steps jump as they arrive; the owner asked
  for one collapsible row.

## Left to the builder

Exact summary wording beyond the pattern above; CSS spacing; which existing labels get running and
done forms. Strings outside the chat screen move to `strings.ts` later (not in this change).
