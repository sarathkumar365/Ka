# Chat: the activity row, the ring and code copy

Part of the [chat flow](index.md).

After a send, one activity row sits right under the owner's message (`layout` in `activity.ts`, drawn by `ActivityRow.tsx`; owner, 19 Dec). It folds every tool step of the turn, and any text the model wrote between steps, into one collapsible row; approvals, notices and the answer stay in place. While the turn runs it shows the Ring (`Ring` from `ui/src/core/`, 32px, the only loading mark in the app; loading rule L1 in `context/design/index.md`) and the current step ("Thinking", "Searching the web"); it stays through steps, model text between them and a decided approval, and stops when the turn ends. Done, it reads like "Searched the web, read a page · 7 steps" and opens to each step (`ToolLine`). Grouping happens when drawing, so a reopened chat looks the same as a live one. A fenced code block in a reply has its own copy button (`Markdown.tsx`, same copy logic as the reply copy, `useCopy.ts`). Every visible chat string, tool labels included (running and done form per tool), comes from `ui/src/lib/strings.ts`.

**Why group when drawing.** The reducer could build groups, but loaded history and live events would each need to; folding in `layout` keeps one path, and saved messages do not change.

**Why the ring stays until the turn ends.** The old `pendingReply` hid the ring as soon as any model text arrived, though tools kept running, so a busy turn sometimes showed nothing (owner, 19 Dec). The row now runs on the phase alone.
