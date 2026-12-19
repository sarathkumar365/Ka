# Design: Ka's UI core

Every screen is built from `ui/src/core/`; a missing piece is added to core, never styled inside a page. The look is option D (`docs/superpowers/specs/2026-12-19-ui-core-redesign-design.md`): raised gradient cards, soft shadows, no card borders, Inter, lapis accent.

## The sheet

`context/design/components.html` shows every core component in both themes. It reads no app code, so it opens from disk: `xdg-open context/design/components.html`, or open the file in any browser. "Light / dark" switches theme.

Each core export has a block marked `data-component="Name"`. `ui/src/core/sheet.test.ts` fails when an export has no block, or when a token line in `core/tokens.css` is not in the sheet's `<style>` verbatim. Any change to core updates the sheet in the same commit. Unmarked pieces (cards, rows, menus, chat) are drawn as approved and join core later.

## Rules

**Tokens** (`core/tokens.css`, the only copy). Ka's existing colours (`--err` for errors); no new ones. Corners: `--r-card` 16 (Card, Composer, Sidebar panel), `--r-row` 14 (Row, Menu, Notice), `--r-ctl` 12 (Button, Field, CodeBlock, Stats cell), `--r-tile` 10 (Tile, IconButton, Menu item, NavItem), `--r-sm` 8 (small Tile; the Checkbox box uses 6). `--raise` gradient, shadows `--sh-card`, `--sh-row`, `--sh-pop`; motion `--S` and `--E`.

**Cards.** `--raise` background, `--sh-card`, no border, padding 18, gap 14. Head: 36px Tile, 14/500 title, 13.5 meta line, optional aside. Actions sit at the right. No blue borders around cards: the only blue outline left is focus inside a field. An approval card is a plain card marked by its lapis Tile.

**Type.** Page title 22/500, card title 17/500, body 15 in `--t2`, meta 13.5 in `--t3`.

**Buttons.** 40px high (32 small), `--r-ctl`, no border, no pills. Primary lapis, secondary `--surf2`, outline (inset hairline), quiet (text only), danger (`--err` text).

**Fields.** 46px, `--r-ctl`, `--bg` fill, hairline border. Focus is a lapis border plus a 3px `--lapis-wash` ring drawn as a box shadow inside the field's own box; other focusable elements keep the 2px outline. An error turns the border and the hint `--err`.

**Status.** Pill Chips (grey, lapis, sage, err) with an optional dot. Notices: info, error (`role="alert"`), ok.

**Icons.** Lucide line icons, stroke 1.5, 16px in Tiles and buttons (20 by default elsewhere). Names are in `ICON_NAMES`.

**Loading.** The Ring is the only loading mark.

| Rule | When | What |
|---|---|---|
| L1 | Ka is working (chat turn) | The Ring in the ActivityRow under the person's message. Nothing else moves; the Composer shows no status text. |
| L2 | A button is busy | `Button busy busyLabel="Running"`: a 16px Ring in place of the icon, the verb as label, same width, disabled, `aria-busy`. |
| L3 | A page or list is loading | A centred Ring where the content will be, only after 300 ms. |
| L4 | A long job with steps | The Ring with the current step under it (onboarding's KaRing). |

**Clipping.** A wrapper that clips sideways (`overflow-x: clip`, for slide animations) adds `c-bleed` (`padding-inline: 8px; margin-inline: -8px`) so focus rings and card shadows show.

## Components

| Export | One line |
|---|---|
| `Button` | Kinds primary, secondary (default), outline, quiet, danger; md or sm; optional icon; busy (L2). |
| `ButtonLink` | A router link that looks like a Button. |
| `IconButton` | Square icon-only button with `aria-label`; `pressed` makes it a toggle; `badge` adds a CountBadge. |
| `CountBadge` | The small count; always rendered, scales in when the count is above 0. |
| `Icon` | One Lucide icon by name; `ICON_NAMES` lists them, `IconName` types them. |
| `Ring` | Ka's loading mark; 16 by default, 32 in chat; still under reduced motion. |
| `Field` | Label, control, then hint or error. |
| `Input`, `Textarea`, `Select` | Native controls with the field look (`c-in`); every native prop and ref passes through. |
| `Checkbox` | Native checkbox with a drawn box. |
| `Switch` | On/off `role="switch"`; without `onClick` it only shows the state. |
| `Segmented` | A row of exclusive options; the picked one is pressed. |
| `Chip` | Status pill: grey, lapis, sage, err; optional dot. |
| `Notice` | Message in the page: info, error, ok, with its icon. |

Visible text comes from `ui/src/lib/strings.ts`; core components carry none of their own.
