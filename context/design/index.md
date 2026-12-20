# Design: Ka's UI core

Every screen is built from `ui/src/core/`; a missing piece is added to core, never styled inside a page. The look is option D (`docs/superpowers/specs/2026-12-19-ui-core-redesign-design.md`): raised cards, soft shadows, no card borders, Inter, lapis accent.

## The sheet

`context/design/components.html` shows every core component in both themes; open it in any browser.

Each core export has a block marked `data-component="Name"`. `ui/src/core/sheet.test.ts` fails when one is missing, or a token line of `core/tokens.css` is missing from the same theme block of the sheet. Any core change updates the sheet in the same commit. The Sidebar and NavItem live in `ui/src/app/Sidebar.tsx` with `app/shell.css`, which the sheet also pastes verbatim (the test checks every rule of base, controls, containers and shell CSS). Chat pieces (Bubble, ActivityRow, ToolLine, ReplyActions, FeedbackNote, CodeBlock, AttachmentChip, ApprovalCard, Composer, ModelChip) are built from core in `ui/src/features/chat`; their look lives in `ui/src/styles.css` and the sheet copies those rules (not test-checked: keep them in step by hand).

## Rules

**Tokens** (`core/tokens.css`, the only copy). Ka's colours (`--err` for errors). Corners: `--r-card` 16 (Card, Composer), `--r-row` 14 (Row, Menu, Notice), `--r-ctl` 12 (Button, Field, Stats cell), `--r-tile` 10 (Tile, IconButton, Menu item), `--r-sm` 8 (small Tile). `--raise` gradient; shadows `--sh-card`, `--sh-row`, `--sh-pop`; motion `--S`, `--E`.

**Cards.** `--raise`, `--sh-card`, no border, padding 18, gap 14. Head: 36px Tile, 14/500 title, 13.5 meta, optional aside. The only blue outline is field focus; an approval card is a plain card with a lapis Tile.

**Type.** Page title 22/500, card title 17/500, body 15 `--t2`, meta 13.5 `--t3`.

**Buttons.** 40px (32 small), `--r-ctl`, no border, no pills. Kinds: primary lapis, secondary `--surf2`, outline, quiet, danger.

**Fields.** 46px, `--r-ctl`, `--bg` fill, hairline border. Focus: lapis border plus a 3px `--lapis-wash` shadow inside the box; other elements keep the 2px outline. An error turns border and hint `--err`.

**Status.** Pill Chips (grey, lapis, sage, err), optional dot. Notices: info, error (`role="alert"`), ok.

**Icons.** Lucide, stroke 1.5, 16px in Tiles and buttons (20 elsewhere).

**Loading.** The Ring is the only loading mark.

| Rule | When | What |
|---|---|---|
| L1 | Ka is working (chat turn) | The Ring in the ActivityRow; nothing else moves. |
| L2 | A button is busy | `Button busy busyLabel="Running"`: 16px Ring for the icon, verb for label, same width, `aria-busy`. |
| L3 | A page or list is loading | `Loading`: a centred Ring where the content will be, only after 300 ms. |
| L4 | A long job with steps | Ring and the current step (onboarding's KaRing). |

**Clipping.** A wrapper with `overflow-x: clip` adds `c-bleed` (8px padding, -8px margin) so focus rings and shadows show.

## Components

| Export | One line |
|---|---|
| `Button` | Kinds primary, secondary (default), outline, quiet, danger; md or sm; icon; busy (L2). |
| `ButtonLink` | A router link styled as a Button. |
| `IconButton` | Icon-only, `aria-label`; `pressed` toggles; `badge` adds a CountBadge; native props and ref pass through. |
| `CountBadge` | Small count; always rendered, scales in above 0. |
| `Icon` | One icon by name (`ICON_NAMES`, `IconName`). |
| `Ring` | The loading mark; 16 default, 28 in chat; still under reduced motion. |
| `Field` | Label, control, then hint or error; the control gets `aria-invalid` and `aria-describedby`. |
| `Input`, `Textarea`, `Select` | Native controls, field look; native props and ref pass through. |
| `Checkbox` | Native checkbox, drawn box. |
| `Switch` | `role="switch"`; without `onClick` it only shows state; optional `title` is the hover hint (why it is read only). |
| `Segmented` | Exclusive options. |
| `Chip` | Status pill: grey, lapis, sage, err; optional dot. |
| `Notice` | Message in the page: info, error, ok. |
| `Card` | Raised container (`div`, `section`, `form`); `c-card-list` for rows. |
| `CardHead`, `CardActions` | Tile, title, meta, aside; and the right-aligned button strip. |
| `Tile` | 36px (28 `sm`) icon square: lapis, sage, grey. |
| `Row` | A list item: flat raised strip. |
| `Stats` | Labelled figures on a recessed strip. |
| `EmptyState` | Tile, title, line in a card; `tabIndex={-1}` for focus. |
| `PageHeader`, `Section` | Title, line, action; a titled group. |
| `SettingRow` | A line in a list Card; optional `lead` (a small Tile); `to` makes it a link with a chevron. |
| `Menu`, `MenuItem`, `MenuSeparator` | Caller draws the trigger. Closes on Escape, outside click, Tab, a pick (not a `keepOpen` item); focus returns. |
| `Loading` | L3 Ring after `delayMs` (300), `role="status"`. |

Visible text comes from `ui/src/lib/strings.ts`.
