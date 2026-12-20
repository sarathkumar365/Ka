# Design: Ka's UI core

Every screen is built from `ui/src/core/`; a missing piece is added to core, never styled inside a page. The look is option D (`docs/superpowers/specs/2026-12-19-ui-core-redesign-design.md`): raised cards, soft shadows, no card borders, Inter, lapis accent.

## The sheet

`context/design/components.html` shows every core component in both themes; open it in any browser.

Each core export has a block marked `data-component="Name"`. `ui/src/core/sheet.test.ts` fails when one is missing, or a token line of `core/tokens.css` is missing from the same theme block of the sheet. Any core change updates the sheet in the same commit. The Sidebar and NavItem live in `ui/src/app/Sidebar.tsx` with `app/shell.css`, which the sheet also pastes verbatim (the test checks every rule of base, controls, containers and shell CSS). It also fails when a class rule in `styles.css` or core CSS has no component that uses it (classes set only at runtime are listed in its `ALLOWED_DYNAMIC`). Chat pieces (Bubble, ActivityRow, ToolLine, ReplyActions, FeedbackNote, CodeBlock, AttachmentChip, ApprovalCard, Composer, ModelChip) are built from core in `ui/src/features/chat`; their look lives in `ui/src/styles.css` and the sheet copies those rules (not test-checked: keep them in step by hand).

## Screenshots

Each sheet section row (not Tokens) ends, at its right, with a screenshot of the real app showing its components: `context/design/shots/<section>-<dark|light>.png`. The Light / dark switch swaps them; below 900px a figure drops under its components.

Retake with `uv run python scripts/ui_shots.py` (installed Google Chrome; `playwright` is a dev dependency and downloads no browser). It builds the UI, seeds a fresh temp folder with made-up content (`scripts/ui_demo_data.py`: one demo account, generated password), starts `ka serve` on a free port, signs in through the API, shoots at 1280x800 (390x844 for `nav-phone` and `nav-phone-bar`, the closed top bar) in both themes, then stops the server and deletes the folder, also after a failure. Live data and :8000 are never touched; exit code 1 if a section fails. Two shots are staged: `loading` answers the Run request itself so no run ends, and `notices` refuses the onboarding send.

Look at every PNG after a retake and redo any that is cut off, blank or on the wrong screen. `sheet.test.ts` fails when a section's dark or light file is missing. Demo text stays generic: no real data, ever.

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

**Clipping.** A wrapper with `overflow-x: clip` adds `c-bleed` (8px padding, -8px margin) so focus rings and shadows show. Full-width controls in a clipping box (`.c-nav`, ActivityRow pill) draw focus inside (`outline-offset: -2px`); composer buttons keep 44px tap targets via a 4px `::after`.

## Components

Every core export with its one line: [core-components.md](core-components.md).

Visible text comes from `ui/src/lib/strings.ts`, for every screen.
