# UI core and redesign: design

Date: 2026-12-19. Approved by the owner from the mockup sheet (option D plus the marked loading picks). The approved sheet is kept as `2026-12-19-ui-core-mockup.html` next to this file.

## Why

Ka's screens were each built by hand. Cards use five corner sizes, each page writes its own card markup, loading looks different on every screen (the chat ring, "Running…" text, "Sending…" text, blank screens), and fields get their sides and focus ring cut off by the wrappers that slide onboarding steps and Pending cards. Navigation sits in an overlay drawer at every width, so moving between Chat, Pending, Loops and Activity takes extra clicks. The owner wants a clean, minimal, modern look that stays consistent, a sidebar like other chat apps, a tidier Loops page, and one place every agent builds UI from.

## Goals

- One design language, drawn from Ka's existing colours, Inter and the lapis accent, applied to every screen.
- One shared component folder, `ui/src/core/`, that every page uses. A missing piece is added there, never copied into a page.
- A living component sheet, `context/design/components.html`, that shows every core component in both themes and is kept in step with the code.
- No clipped fields anywhere: focus is drawn inside the field.
- One loading rule per situation.
- A left sidebar: fixed on desktop, a drawer on phones.
- A compact Loops page.
- Old styles, components and duplicate code removed once nothing uses them.

## Non-goals

- No component library (shadcn, Radix): `decisions.md` keeps the design bespoke.
- No new colours beyond what exists (`--err` is already defined for auth errors; it becomes the error colour everywhere).
- No server or API changes.
- No feature flag: this is the standard UI.
- No change to chat behaviour (activity row grouping, edit, copy, attachments, voice) beyond its look and the loading rule.
- The onboarding canvas ring (`KaRing`) keeps its choreography; only its surrounding page is restyled.

## Anti-goals

- Blue borders around cards. The only blue outline left is focus inside a field.
- Two loading marks at once in chat.
- Pages that style their own cards or buttons.

## The design language (option D)

C's raised look with A's corners.

| Token | Value |
|---|---|
| `--r-card` | 16px: Card, Composer, Sidebar panel |
| `--r-row` | 14px: Row, Menu, Notice |
| `--r-ctl` | 12px: Button, Field, CodeBlock, Stats cell |
| `--r-tile` | 10px: Tile, IconButton, Menu item, NavItem |
| `--r-sm` | 8px: small Tile, Checkbox box uses 6px |
| `--raise` | `linear-gradient(180deg, var(--surf2), var(--surf))` |
| `--sh-card` | dark `0 1px 0 rgba(255,255,255,.04) inset, 0 8px 24px rgba(0,0,0,.22)`; light `0 1px 2px rgba(0,0,0,.06), 0 8px 24px rgba(0,0,0,.06)` |
| `--sh-row` | dark `0 1px 0 rgba(255,255,255,.03) inset, 0 4px 14px rgba(0,0,0,.16)`; light `0 1px 2px rgba(0,0,0,.06)` |
| `--sh-pop` | dark `0 12px 32px rgba(0,0,0,.4)`; light `0 12px 32px rgba(0,0,0,.14)` |
| Colours | unchanged: `--bg --surf --surf2 --line --t1 --t2 --t3 --lapis --lapis-hi --lapis-btn --lapis-wash --sage --err --scrim` |

- Cards: `--raise` background, `--sh-card`, no border, padding 18px, gap 14px.
- Card head: a 36px Tile (lapis, sage or grey wash with the icon), a 14px/500 title and a 13.5px meta line, optional aside on the right.
- Type: page title 22/500, card title 17/500, body 15 in `--t2`, meta 13.5 in `--t3`.
- Buttons: 40px high (32px small), `--r-ctl`, no border. Primary lapis, secondary `--surf2`, outline (inset hairline), quiet (text only), danger (`--err` text). Actions sit at the right of a card.
- Fields: 46px, `--r-ctl`, `--bg` fill, hairline border. Focus: lapis border plus `0 0 0 3px var(--lapis-wash)`, drawn as a box shadow so wrappers with `overflow-x: clip` keep 4px of room (see Clipping).
- Status: pill Chips (grey, lapis, sage, error) with an optional dot.
- Lists: Rows (`--surf`, `--sh-row`, `--r-row`) or divided SettingRows inside a Card.
- Icons: Lucide line icons at 16px in Tiles and buttons, stroke 1.5.

## Loading rules (owner's picks)

| Situation | Rule |
|---|---|
| L1 Ka is working (chat turn) | The signature Ring inside the ActivityRow under the person's message. It is the only loading mark in chat: the Composer shows no status text, and the docked Entity dims to 40% and never moves while Ka works. |
| L2 A button is busy | A 16px Ring replaces the button's icon and the label becomes the verb ("Running", "Saving"). The button keeps its width, is disabled and has `aria-busy`. |
| L3 A page or list is loading | A centred Ring where the content will be, shown only after 300 ms. |
| L4 A long job with steps | The Ring with the current step under it. Onboarding's existing KaRing already does this and stays. |

The Ring is the existing design ring (`ringPath.ts`), moved into core.

## Clipping

Root cause: `.obstack` and `.pstack` use `overflow-x: clip` for their slide animations, and fields fill the full width, so the outside focus outline and any shadow are cut. Fix at the root: fields draw focus inside their own box (border plus box shadow ring 3px), and every clipping wrapper reserves room with `padding-inline: 8px; margin-inline: -8px` so card shadows and focus rings show. `.reveal` already uses this pattern; the core gives it one class, `c-bleed`, used by all three.

## Navigation

- Width 900px and up: a fixed 272px Sidebar on the left of every signed-in screen. Phone (below 900px): the same Sidebar slides in as a drawer from a menu button in the top bar.
- Sidebar, top to bottom: Ka wordmark, New chat button, NavItems for Pending (with count), Loops and Activity, then the chat list (This week, Earlier), then Settings with the username at the foot.
- Phone top bar: menu IconButton, Ka wordmark, and on the right the Pending IconButton with its CountBadge.
- Exactly one element carries `data-pending-bell` at a time (the onboarding ring flies to its badge): the Sidebar's Pending NavItem on desktop, the top bar's Pending button on phones.
- Settings drops its "More > Activity log" row; the Sidebar has it.

## Chat scrolling

Today the message list is only as wide as the 720px text column, so the wheel over the space beside it does nothing. The scroll area becomes the whole chat pane, with the text column centred inside it (owner, 19 Dec).

## Loops page

- PageHeader "Loops" with its line and a "New task" primary button on the right.
- One Row per task: Tile (lapis when active, grey when paused), name, meta line (schedule · next run · last result), status Chip, a small "Run" button (busy rule L2), and a ⋯ IconButton opening a Menu.
- Menu: Pause or Resume; Allow direct writes or Back to shadow mode (confirm kept); Show runs; Delete (danger, confirm kept, hidden for built-in tasks).
- Show runs opens a panel under the Row: the brief, approved and rejected counts, the could-go-direct hint, and the run list.
- New task opens the form in a Card at the top with Cancel and Save task; it closes after a save.
- Errors show as an error Notice in the Row's panel.

## Core folder

`ui/src/core/` holds the tokens, base element styles, and these components (the names the owner uses):
Button, ButtonLink, IconButton, CountBadge, Icon, Ring, Loading, Field, Input, Textarea, Select, Checkbox, Switch, Segmented, Chip, Notice, Card, CardHead, CardActions, Tile, Row, Stats, EmptyState, PageHeader, Section, SettingRow, Menu, MenuItem, MenuSeparator, Sidebar pieces (NavItem).

Chat-only pieces (ActivityRow, ToolLine, Composer, ApprovalCard, ReplyActions, Feedback, CodeBlock, ModelPicker, AttachmentChips, Bubble) stay in `features/chat` and are built from core parts. `lib/` keeps non-visual code (`api`, `strings`, `stream`, `theme`).

## Living sheet

- `context/design/components.html` is a static page that shows every core component and the chat pieces in option D, with a light and dark switch. Each component is marked `data-component="Name"`.
- It reads no app code, so it opens from disk in any browser.
- A UI test fails when a core export has no `data-component` entry in the sheet, or when a token value in `core/tokens.css` differs from the sheet's.
- `context/design/index.md` holds the rules above in short form, the component list with one line each, and how to open the sheet.
- `AGENTS.md` gains the rule: build UI from `ui/src/core/`, add missing pieces there, and update the sheet in the same commit.

## What the owner decided

- Option D, A's corners on C's look, everywhere, buttons included (no pill buttons).
- No blue borders on cards; ApprovalCard is a plain Card marked by its lapis Tile.
- Loading picks L1a, L2a, L3a, L4a.
- Sidebar approach A; Loops page as above.
- Shared components live in `ui/src/core/`.
- The sheet lives in the design folder, can be reopened any time, and agents keep it current.
- Clean up old code once replaced.

## Calls made by the builder (owner to check)

- The docked Entity in the Composer stays as Ka's mark but dims to 40% and holds still while Ka works, so the Ring is the only moving mark.
- The Composer uses `--r-card` (16px), not the mockup's 20px, to keep A's corners.
- The phone top bar keeps the Pending button, so Pending is one tap away and the onboarding ring has a target.
- The Sidebar breakpoint is 900px.
- Strings on every page touched move into `ui/src/lib/strings.ts`.

## Left to the builder

Exact spacing inside each page, animation timings (reuse `--S` and `--E`), and how each existing test is adapted to the new markup, as long as the rules above hold.

## Real-app screenshots in the sheet (owner, 19 Dec)

Each section row of the sheet ends at its right with a screenshot of the real app showing that section, in the current theme, sized so the row stays readable. A script (`scripts/ui_shots.py`) seeds generic demo data, runs a throwaway server, and captures every section with the installed Chrome; agents rerun it whenever core or the sheet changes. Screenshots never use real data, because they are committed to the repo.
