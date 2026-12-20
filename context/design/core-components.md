# Design: core components

Part of the [design rules](index.md). Every export of `ui/src/core/index.ts`, one line each; the living sheet shows them all.

| Export | One line |
|---|---|
| `Button` | Kinds primary, secondary (default), outline, quiet, danger; md or sm; icon; busy (L2). |
| `ButtonLink` | A router link styled as a Button. |
| `IconButton` | Icon-only, `aria-label`; `pressed` toggles; `badge` adds a CountBadge; native props and ref pass through. |
| `CountBadge` | Small count; always rendered, scales in above 0. |
| `Icon` | One icon by name (`ICON_NAMES`, `IconName`). |
| `Ring` | The loading mark; 16 default, 21 in chat (in the 28px slot of the done tile), 36 in `Loading`; the viewBox (-15..15) is the widest the ring gets, so it fills its box at every size; still under reduced motion. |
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
| `Menu`, `MenuItem`, `MenuSeparator` | Caller draws the trigger. Opens on the checked item (else the first); arrows, Home and End move. Closes on Escape, outside click, Tab, a pick (not a `keepOpen` item); focus returns. |
| `Loading` | L3 Ring after `delayMs` (300), `role="status"`. |
