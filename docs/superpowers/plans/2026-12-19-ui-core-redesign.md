# UI core and redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every Ka screen is built from one shared component folder, `ui/src/core/`, in the approved option-D look, with a sidebar, a compact Loops page, one loading rule per situation, no clipped fields, and a living component sheet that tests keep in step with the code.

**Architecture:** Task 1 and 2 build `ui/src/core/` (tokens, base styles, components) plus the sheet `context/design/components.html` and a sync test. Tasks 3 to 7 move each area onto core and delete its old styles and markup as they go. Task 8 sweeps what is left: dead CSS, moved files, page strings. No server change.

**Tech Stack:** React 19, react-router 7, TanStack Query, Vite, plain CSS with custom properties (Tailwind import stays for its reset only), lucide-react icons, Vitest + Testing Library + jsdom.

**Spec:** `docs/superpowers/specs/2026-12-19-ui-core-redesign-design.md` (approved mockup: `docs/superpowers/specs/2026-12-19-ui-core-mockup.html`)

## Global Constraints

- Branch off `chat-activity` (it holds the ActivityRow, strings file and select/textarea fixes this plan builds on; it is not merged to main yet). Work in a worktree.
- Token values exactly as in the spec table: `--r-card 16px`, `--r-row 14px`, `--r-ctl 12px`, `--r-tile 10px`, `--r-sm 8px`, `--raise`, `--sh-card`, `--sh-row`, `--sh-pop` (dark and light values from the spec). Existing colour tokens keep their values; `--err` (already in `styles.css`) is the error colour everywhere.
- No borders on cards. The only lapis outline is focus inside a field: `border-color: var(--lapis); box-shadow: 0 0 0 3px var(--lapis-wash)`.
- Core CSS classes use the `c-` prefix (`c-card`, `c-btn`, …) so old classes can be found and deleted.
- Every core export has a `data-component="<ExportName>"` block in `context/design/components.html`. Any change to `ui/src/core/` updates the sheet in the same commit.
- Loading: L1 Ring in ActivityRow only; L2 `Button busy`; L3 `Loading` after 300 ms; L4 Ring + step (onboarding KaRing unchanged).
- Visible text comes from `ui/src/lib/strings.ts`. Error text shown to people is `errorText(e)` or `GENERIC` from `lib/api.ts`, never a raw error.
- No new dependencies. No component library. No feature flag.
- Before editing, list the files and callers affected (`AGENTS.md`). Code that finds elements by class (`querySelector`, `closest`) is a caller: `features/onboarding/StepSend.tsx` (`[data-pending-bell] .badge`), `features/pending/PendingPage.tsx` (`.pcard[data-pos="current"] button, .cleared`), `features/onboarding/OnboardingPage.tsx` (`main.screen`). A task that renames or removes one of those classes updates the caller in the same commit.
- Tests stay few: one per risky behaviour. Keep every existing test passing; adapt selectors when markup changes, never delete a test's assertion about behaviour.
- When a flow changes, update its `context/flows/` doc in the same commit (flow-docs skill: 500 to 700 words, split into a folder if longer, update `context/index.md`).
- Old code a task replaces is deleted in that task: its CSS rules, components and helpers. Nothing is kept "for later".
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Checks for every task: `cd ui && npx vitest run`, `npx tsc -b`, `npm run lint` (warning count not above the start of the task), `npm run build`.
- Browser check for Tasks 3 to 7: build, then run a throwaway server on a scratch copy of the data (copy the data folder to the scratchpad, point a scratch `config.yaml` at it through `KA_CONFIG`, `uv run ka serve --port 8011`, set a generated test password on the copy only). Check desktop 1280 wide and phone 375 wide, dark and light, against `context/design/components.html`. Stop the server and delete the copy afterwards. Never use the live data or `ka.service`.

## Review Focus

1. Phone width (below 900px): the Sidebar is a drawer that closes on navigation and on the scrim, and exactly one `data-pending-bell` element exists, so the onboarding ring lands on a visible badge. Test in Task 3.
2. A busy Button cannot fire twice and keeps its width, so actions next to it do not jump. Test in Task 1.
3. Keyboard: a Menu opens from its button, Escape closes it and focus returns to the button; Tab never lands on items of a closed Menu. Test in Task 2.
4. Light theme: gradient cards, shadows and Chips stay readable; error Notice text meets contrast. Checked in each browser step.
5. Scrolling with the wheel or a trackpad over the empty space beside the chat column scrolls the messages. Checked in the Task 5 browser step.
6. Fields at full width inside `.obstack`, `.pstack` and `.reveal` show their whole border and focus ring. Checked in the Task 4 and Task 6 browser steps (the onboarding Basics step and a Pending bundle card).

---

### Task 1: Core tokens, base styles and controls, with the sheet and its sync test

**Files:**
- Create: `ui/src/core/tokens.css`, `ui/src/core/base.css`, `ui/src/core/controls.css`
- Create: `ui/src/core/Icon.tsx` (moved from `ui/src/lib/icons.tsx`), `ui/src/core/Ring.tsx` + `ui/src/core/ringPath.ts` (moved from `ui/src/features/chat/ThinkingRing.tsx` and `ringPath.ts`)
- Create: `ui/src/core/Button.tsx`, `ui/src/core/IconButton.tsx`, `ui/src/core/Field.tsx`, `ui/src/core/Toggle.tsx`, `ui/src/core/Chip.tsx`, `ui/src/core/Notice.tsx`, `ui/src/core/index.ts`
- Create: `context/design/index.md`, `context/design/components.html`
- Test: `ui/src/core/Button.test.tsx`, `ui/src/core/sheet.test.ts`; move `ui/src/lib/icons.test.tsx` to `ui/src/core/Icon.test.tsx` (import path only; its assertions stay)
- Modify: `ui/src/styles.css` (token block and base element rules move out; `@import` the three core CSS files at the top after Tailwind), every importer of `lib/icons` and `ThinkingRing` (paths only), `AGENTS.md`, `context/index.md`, `ui/src/lib/strings.ts`
- Docs: `context/flows/chat/activity.md` and `context/flows/chat/feedback.md` (they name `ThinkingRing` and `lib/icons`; point them at `ui/src/core/`), `context/flows/pwa.md` (tokens and base styles now in `ui/src/core/*.css`), `context/index.md` (new row: design, `context/design/index.md`, sources `ui/src/core/*`; fix rows that list `lib/icons.tsx` or the chat ring files)

**Interfaces:**
- Produces (all exported from `ui/src/core/index.ts`):
  - `Icon({ name: IconName; size?: number })`, `type IconName`, `ICON_NAMES`. Add Lucide icons `menu` (Menu), `more` (MoreHorizontal), `play` (Play), `pause` (Pause), `trash` (Trash2), `loop` (Repeat), `list` (List), `settings` (Settings), `alert` (CircleAlert), `info` (Info), `memory` (Lightbulb), `search` (Search), `doc` (FileText is `file`; add `doc` as ScrollText), `calendar` (CalendarClock).
  - `Ring({ size?: number })` (default 16; the chat ActivityRow passes 32). Class `c-ring`. Same geometry and reduced-motion behaviour as today.
  - `Button(props: ButtonHTMLAttributes & { kind?: 'primary' | 'secondary' | 'outline' | 'quiet' | 'danger'; size?: 'md' | 'sm'; icon?: IconName; busy?: boolean; busyLabel?: string })`. Default kind `secondary`, size `md`, `type="button"` unless given. When `busy`: disabled, `aria-busy="true"`, Ring 16 in place of the icon, label `busyLabel ?? children`; the idle and busy labels share one grid cell so the width never changes.
  - `ButtonLink(props: LinkProps & { kind?; size?; icon? })` for links that look like buttons.
  - `IconButton(props: ButtonHTMLAttributes & { icon: IconName; label: string; pressed?: boolean; size?: 'md' | 'sm'; badge?: number })`. `aria-label={label}`, `aria-pressed` only when `pressed` is given. `badge` renders `CountBadge`.
  - `CountBadge({ count: number })`: class `c-badge`, always rendered, `data-on={count > 0}` (keeps today's scale-in).
  - `Field({ label: string; hint?: string; error?: string; children: ReactNode })` (a `<label className="c-field">`), `Input`, `Textarea`, `Select` (thin wrappers adding `c-in`; forward refs and all native props).
  - `Checkbox({ checked: boolean; onChange: (v: boolean) => void; label: ReactNode; disabled?: boolean })` (native input, custom box via CSS), `Switch({ on: boolean; label: string; onClick?: () => void; describedBy?: string })` (today's settings switch, `role="switch"`), `Segmented<T extends string>({ label: string; options: { value: T; label: string }[]; value: T | null; onChange: (v: T) => void })`.
  - `Chip({ tone?: 'grey' | 'lapis' | 'sage' | 'err'; dot?: boolean; children })`.
  - `Notice({ tone?: 'info' | 'error' | 'ok'; children; role?: 'alert' | 'status' })`. Default role: `alert` for error, `status` otherwise. Icon `info`, `alert` or `check`.
  - CSS utility `c-bleed` (`padding-inline: 8px; margin-inline: -8px`) for clipping wrappers.

- [ ] **Step 1: Write the failing tests**

`ui/src/core/Button.test.tsx`:
```tsx
test('a busy button is disabled, says busy, keeps its label slot, and ignores clicks', () => {
  const onClick = vi.fn()
  render(<Button kind="primary" busy busyLabel="Running" onClick={onClick}>Run now</Button>)
  const b = screen.getByRole('button', { name: /Running/ })
  expect(b).toHaveProperty('disabled', true)
  expect(b.getAttribute('aria-busy')).toBe('true')
  expect(b.querySelector('.c-ring')).not.toBeNull()
  expect(b.textContent).toContain('Run now') // idle label kept (hidden) so the width holds
  fireEvent.click(b)
  expect(onClick).not.toHaveBeenCalled()
})
```

`ui/src/core/sheet.test.ts` (reads files with `node:fs`, path from `import.meta.url` up to the repo root):
```ts
test('every core export has a block in the component sheet', () => {
  const sheet = readFileSync(SHEET, 'utf8')
  const missing = Object.keys(core).filter((n) => /^[A-Z]/.test(n) && !sheet.includes(`data-component="${n}"`))
  expect(missing).toEqual([])
})
test('the sheet uses the same token values as core/tokens.css', () => {
  // every `--name: value;` in tokens.css (both theme blocks) appears verbatim in the sheet's <style>
  expect(tokenLines(readFileSync(TOKENS, 'utf8')).filter((l) => !sheetStyle.includes(l))).toEqual([])
})
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd ui && npx vitest run src/core`
Expected: FAIL, modules `./Button` and `./index` not found.

- [ ] **Step 3: Build the tokens and base styles**

Move the `:root, [data-theme="dark"]` and `[data-theme="light"]` blocks (and the separate `--err` blocks) from `styles.css` into `core/tokens.css`, adding the new tokens with the spec's exact values. Move the element base rules (`*`, `html/body`, `body`, form element font reset, select/textarea look, `:focus-visible`, `::placeholder`, `.ic`, `.vh`, `prefers-reduced-motion`) into `core/base.css`. Field focus: `.c-in:focus-visible { outline: none; border-color: var(--lapis); box-shadow: 0 0 0 3px var(--lapis-wash) }`; other focusable elements keep the outline.

- [ ] **Step 4: Build the controls**

Write the components listed under Interfaces and their CSS in `core/controls.css`, matching sections 3 and 4 of the approved mockup (option D). Move `Icon` and `Ring` (with `ringPath.ts` and its test if any) into core and update every import; delete `lib/icons.tsx`, `features/chat/ThinkingRing.tsx`, `features/chat/ringPath.ts`. Rename the Ring CSS from `.thinking-ring/.tr-edge/.tr-arc` to `.c-ring/.c-ring-edge/.c-ring-arc`. Move the settings `Switch` here and make `SettingsPage` import it.

- [ ] **Step 5: Write the sheet and the design rules doc**

`context/design/components.html`: start from the approved mockup, keep only option D, the picked loading rule per row, sections 3 to 8, the light/dark switch and the ring script. Its `<style>` holds `tokens.css` verbatim. Wrap each core component's example in `<div data-component="Button">…</div>` (one per export). Label each block with the component name. `context/design/index.md` (under 700 words): the rules from the spec (tokens, cards, type, buttons, fields, status, loading L1 to L4, clipping, no blue card borders), the component list with one line each, and how to open the sheet (`xdg-open context/design/components.html`, or open the file in any browser). Add both to `context/index.md`. Add to `AGENTS.md` under Structure: "UI: build screens from `ui/src/core/` (rules: `context/design/index.md`). A missing piece is added to core, never styled inside a page. Any change to core updates `context/design/components.html` in the same commit; `ui/src/core/sheet.test.ts` checks it."

- [ ] **Step 6: Run the checks**

Run: `cd ui && npx vitest run && npx tsc -b && npm run lint && npm run build`
Expected: all tests pass (the two new ones included), no type errors, lint warnings not above the start count, build succeeds.

- [ ] **Step 7: Commit**

```bash
git add ui/src/core ui/src/styles.css ui/src context/design context/index.md AGENTS.md
git commit -m "feat(ui): core tokens, base styles and controls; living component sheet"
```

---

### Task 2: Core containers, menu and page loading

**Files:**
- Create: `ui/src/core/Card.tsx`, `ui/src/core/Row.tsx`, `ui/src/core/Page.tsx`, `ui/src/core/Menu.tsx`, `ui/src/core/Loading.tsx`, `ui/src/core/containers.css`
- Test: `ui/src/core/Menu.test.tsx`, `ui/src/core/Loading.test.tsx`
- Modify: `ui/src/core/index.ts`, `context/design/components.html`, `context/design/index.md`

**Interfaces:**
- Consumes: Task 1 `Icon`, `Ring`, `IconName`, `Button`.
- Produces:
  - `Card({ as?: 'div' | 'section' | 'form'; className?: string; children; ...rest })` (`c-card`: `--raise`, `--sh-card`, radius `--r-card`, padding 18, gap 14, no border).
  - `CardHead({ icon: IconName; tone?: 'lapis' | 'sage' | 'grey'; title: ReactNode; meta?: ReactNode; aside?: ReactNode })`.
  - `CardActions({ children })` (right-aligned, wraps).
  - `Tile({ icon: IconName; tone?: 'lapis' | 'sage' | 'grey'; size?: 'md' | 'sm' })` (36px or 28px).
  - `Row({ as?; children; className? })` (`c-row`: `--surf`, `--sh-row`, `--r-row`, padding 12/14, flex, gap 12).
  - `Stats({ items: { label: string; value: ReactNode }[] })`.
  - `EmptyState({ icon: IconName; title: string; body?: string; tone?: 'sage' | 'grey' })`; focusable with `tabIndex={-1}` (Pending moves focus to it).
  - `PageHeader({ title: string; sub?: ReactNode; action?: ReactNode })`.
  - `Section({ title: string; children })` and `SettingRow({ title: ReactNode; detail?: ReactNode; action?: ReactNode; to?: string })` (with `to`, the row is a router `Link` with a chevron).
  - `Menu({ label: string; trigger: (p: { open: boolean; toggle: () => void; ref: Ref<HTMLButtonElement> }) => ReactNode; children; placement?: 'below-end' | 'above-start' })`, `MenuItem({ icon?: IconName; danger?: boolean; checked?: boolean; onSelect: () => void; children })`, `MenuSeparator()`. Closes on Escape, outside click, and after `onSelect`; returns focus to the trigger; focuses the first item on open; renders nothing when closed.
  - `Loading({ label?: string; delayMs?: number })`: centred Ring after `delayMs` (default 300), `role="status"`, `aria-label={label ?? S.loading}`.
  - Add `loading: 'Loading'` to `S`.

- [ ] **Step 1: Write the failing tests**

`Menu.test.tsx`:
```tsx
test('a menu opens from its button, Escape closes it and focus returns to the button', async () => {
  render(<Menu label="Task actions" trigger={({ toggle, ref, open }) => <button ref={ref} aria-expanded={open} onClick={toggle}>More</button>}>
    <MenuItem onSelect={() => {}}>Pause</MenuItem>
  </Menu>)
  const btn = screen.getByRole('button', { name: 'More' })
  expect(screen.queryByRole('menuitem', { name: 'Pause' })).toBeNull()
  fireEvent.click(btn)
  expect(document.activeElement).toBe(screen.getByRole('menuitem', { name: 'Pause' }))
  fireEvent.keyDown(document, { key: 'Escape' })
  expect(screen.queryByRole('menu')).toBeNull()
  expect(document.activeElement).toBe(btn)
})
```

`Loading.test.tsx` (fake timers):
```tsx
test('the page loading ring waits 300 ms before it shows', () => {
  vi.useFakeTimers()
  render(<Loading />)
  expect(screen.queryByRole('status')).toBeNull()
  act(() => vi.advanceTimersByTime(300))
  expect(screen.getByRole('status', { name: 'Loading' })).toBeTruthy()
})
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd ui && npx vitest run src/core`
Expected: FAIL, `./Menu` and `./Loading` not found.

- [ ] **Step 3: Implement the containers, Menu and Loading** per the Interfaces and the mockup's sections 5 and 6, CSS in `core/containers.css`.

- [ ] **Step 4: Add every new export to the sheet** with its `data-component` block, and one line each to `context/design/index.md`.

- [ ] **Step 5: Run the checks**

Run: `cd ui && npx vitest run && npx tsc -b && npm run lint && npm run build`
Expected: all pass; `sheet.test.ts` passes with the new exports.

- [ ] **Step 6: Commit**

```bash
git add ui/src/core context/design
git commit -m "feat(ui): core cards, rows, page parts, menu and page loading"
```

---

### Task 3: Sidebar and app shell

**Files:**
- Modify: `ui/src/features/onboarding/StepSend.tsx` (badge selector becomes `[data-pending-bell] .c-badge`), `ui/src/features/onboarding/KaRing.tsx` (comment naming `.badge`), `ui/src/app/Shell.tsx`, `ui/src/app/Sidebar.tsx`, `ui/src/styles.css` (delete `.bar` children styles that move, `.drawer*`, `.outline-btn`, `.iconbtn`, `.textbtn`, `.badge`, `.scrim` if replaced), `ui/src/features/settings/SettingsPage.tsx` (drop "More > Activity log"), `ui/src/lib/strings.ts`
- Create: `ui/src/app/useWide.ts`
- Test: `ui/src/app/Shell.test.tsx`
- Docs: `context/flows/login.md` (Shell), `context/flows/settings.md`, `context/flows/intake.md` (pending-bell target), `context/design/components.html` (Sidebar and NavItem blocks are drawn there already; keep them in step)

**Interfaces:**
- Consumes: `IconButton`, `CountBadge`, `Button`, `Icon`, `Loading`.
- Produces:
  - `useWide(): boolean` — `matchMedia('(min-width: 900px)')`, live.
  - `Sidebar({ mode: 'fixed' | 'drawer'; open: boolean; onClose: () => void; pending: number; username: string | null })` in `app/Sidebar.tsx`, replacing `Drawer`. `NavItem({ to: string; icon: IconName; label: string; count?: number; bell?: boolean })` in the same file (a `NavLink`; `bell` adds `data-pending-bell` and renders `CountBadge`).
  - Layout: `.app` becomes a two-column grid on wide screens (`272px 1fr`); the top bar shows only below 900px.

- [ ] **Step 1: Write the failing test**

`Shell.test.tsx` (route render like `features/auth/routes.test.tsx`, signed-in status, `pending` returning 2 rows, `matchMedia` stubbed per case):
```tsx
test.each([[true, 'desktop'], [false, 'phone']])('one pending bell with its count (wide=%s, %s)', async (wide) => {
  renderSignedIn('/chat', { wide })
  await screen.findByRole('link', { name: /Pending/ })
  const bells = document.querySelectorAll('[data-pending-bell]')
  expect(bells).toHaveLength(1)
  expect(bells[0].querySelector('.c-badge')?.textContent).toBe('2')
})
test('on a phone the sidebar opens from the menu button and closes after navigating', async () => {
  renderSignedIn('/chat', { wide: false })
  fireEvent.click(await screen.findByRole('button', { name: 'Open menu' }))
  expect(screen.getByRole('navigation', { name: 'Ka' }).closest('[data-open]')?.getAttribute('data-open')).toBe('true')
  fireEvent.click(screen.getByRole('link', { name: 'Loops' }))
  await waitFor(() => expect(document.querySelector('.c-sidebar')?.getAttribute('data-open')).toBe('false'))
})
```

- [ ] **Step 2: Run it to see it fail**

Run: `cd ui && npx vitest run src/app`
Expected: FAIL (no `Open menu` button; two or zero bells).

- [ ] **Step 3: Build the Sidebar and the Shell layout**

Sidebar content per spec: Ka wordmark, "New chat" `Button` (icon `plus`), NavItems Pending (`inbox`, count, `bell` when wide), Loops (`loop`), Activity (`list`), the chat list (`This week`, `Earlier`, current chat `aria-current`), and Settings (`settings`) with the username at the foot. `<nav aria-label="Ka">`. Phone top bar: `IconButton icon="menu" label="Open menu"`, Ka wordmark (link to `/chat`), Pending `IconButton` with `badge` and `data-pending-bell`. Keep "pressing the icon of the screen you are on goes back to the last chat" for the top-bar Pending button. Shell's auth wait renders `<Loading />` instead of `null`. The page area stays a `main.screen` element (onboarding scrolls it to the top on each step). Delete the old `Drawer`, the top-bar Settings button and the replaced CSS.

- [ ] **Step 4: Run the checks and the browser check** (Global Constraints). Expected: tests pass; desktop shows the fixed Sidebar, phone shows the top bar and the drawer; onboarding "Review in Pending" ring lands on the visible badge.

- [ ] **Step 5: Update the docs and commit**

```bash
git add ui/src context/flows context/design
git commit -m "feat(ui): sidebar navigation, fixed on desktop and a drawer on phones"
```

---

### Task 4: Pending cards on core

**Files:**
- Create: `ui/src/features/pending/useDecide.ts`, `ui/src/features/pending/PendingCard.tsx`
- Modify: `ui/src/features/pending/{PendingPage,BundleCard,StatementCard,LoopCards}.tsx`, `ui/src/lib/strings.ts`, `ui/src/styles.css` (delete `.kind .ptext .src .swap .stats .lines .strong .diff .cleared` and old `.card` once no user remains; `.pstack` gains `c-bleed`)
- Test: `ui/src/features/pending/PendingCard.test.tsx`
- Docs: `context/flows/pending.md`, `context/flows/loops/index.md` (LoopCards), `context/flows/google.md` (StatementCard)

**Interfaces:**
- Consumes: `Card`, `CardHead`, `CardActions`, `Stats`, `Checkbox`, `Notice`, `Button`, `EmptyState`, `Loading`, `PageHeader`.
- Produces:
  - `useDecide(id: number, onDone: Decided, selected?: number[]): { decide: (approve: boolean) => void; busy: 'yes' | 'no' | null; error: string | null }` — the one approve/reject mutation (today copied four times). Invalidates `keys.pending` always and `keys.activity` on success.
  - `PendingCard({ icon: IconName; tone?: 'lapis' | 'sage' | 'grey'; kind: string; meta?: ReactNode; title: ReactNode; children?: ReactNode; error: string | null; yes: { label: string; busyLabel: string; disabled?: boolean }; no?: { label: string; busyLabel: string }; busy: 'yes' | 'no' | null; onDecide: (approve: boolean) => void })`.
  - Card heads: memory `memory`/lapis, bundle `list`/lapis, statement `file`/sage, scheduled-task change `loop`/lapis, alert `alert`/grey. Kind and button labels move to `S.pending`.
  - Before/after for a replaced memory uses `Stats` with "Saved now" and "Would become".

- [ ] **Step 1: Write the failing test**

```tsx
test('deciding a card shows the busy verb on the pressed button and blocks both buttons', async () => {
  approvePending.mockReturnValue(new Promise(() => {})) // stays pending
  renderCard(<MemoryCard item={memoryRow} onDone={vi.fn()} />)
  fireEvent.click(screen.getByRole('button', { name: 'Approve' }))
  expect(await screen.findByRole('button', { name: /Approving/ })).toHaveProperty('disabled', true)
  expect(screen.getByRole('button', { name: 'Reject' })).toHaveProperty('disabled', true)
  expect(approvePending).toHaveBeenCalledTimes(1)
})
```
(Export the memory card from `PendingPage.tsx` as `MemoryCard` so it can be rendered alone.)

- [ ] **Step 2: Run it to see it fail**

Run: `cd ui && npx vitest run src/features/pending`
Expected: FAIL, `./PendingCard` or `MemoryCard` not found.

- [ ] **Step 3: Move all five cards onto `PendingCard` and `useDecide`**, the page onto `PageHeader`, `Loading` while the list loads, and `EmptyState` (icon `check`, sage) for "Nothing is waiting for you". Keep the one-card stack, its exit animations and focus moving to the next card; the focus selector in `PendingPage.tsx` (today `.pcard[data-pos="current"] button, .cleared`) names the new card button and `.c-empty`.

- [ ] **Step 4: Run the checks and the browser check.** Expected: tests pass (existing `bundle.test.ts`, `statement.test.ts` included); a bundle card's checkboxes and the focus ring on its buttons show whole.

- [ ] **Step 5: Update the docs and commit**

```bash
git add ui/src context/flows
git commit -m "feat(ui): pending cards on core with one decide hook"
```

---

### Task 5: Chat pieces on core

**Files:**
- Modify: `ui/src/features/chat/{ChatPage,ApprovalCard,ActivityRow,ToolLine,ReplyActions,Feedback,Markdown,AttachmentChips,ModelPicker,Composer,Entity}.tsx`, `ui/src/features/voice/MicButton.tsx`, `ui/src/lib/strings.ts`, `ui/src/styles.css`
- Test: adapt `ModelPicker.test.tsx`, `Feedback.test.tsx`, `CodeCopy.test.tsx`, `Markdown.test.tsx` selectors only; new `ui/src/features/chat/ChatBusy.test.tsx`
- Docs: `context/flows/chat/{index,entity,feedback,activity}.md`, `context/flows/models/picker.md`, `context/flows/attachments/upload.md`, `context/flows/voice/index.md`, `context/design/components.html` (chat blocks)

**Interfaces:**
- Consumes: `Card`, `CardHead`, `CardActions`, `Button`, `IconButton`, `Field`, `Textarea`, `Notice`, `Menu`, `MenuItem`, `MenuSeparator`, `Segmented`, `Ring`, `Icon`.
- Produces (look only; props unchanged unless listed):
  - `ApprovalCard`: plain `Card` with `CardHead icon="alert" tone="lapis" title={S.approval.title} meta={S.approval.meta}`, diff block, `CardActions` with No (secondary) and Yes (primary). Decided state unchanged (one line with icon). No border in any state.
  - User message: class `c-bubble` (radius `--r-card`, bottom-right 6px, `--surf2`); edit button becomes `IconButton icon="edit" size="sm"`.
  - `ActivityRow`: a raised pill (`--surf`, `--sh-row`, `--r-ctl`) with `Ring size={28}` while running, a small grey Tile with the chevron when done; open steps inside a `Card`.
  - `ReplyActions` and `Feedback`: `IconButton size="sm"`; the note form becomes the FeedbackNote (`Card` with `Field` + `Textarea`, Cancel and "Send note" `Button`, busy L2).
  - `CodeBlock` (in `Markdown.tsx`): header bar with the language name (from the `language-*` class, else "code") and a copy `IconButton`; body `pre`.
  - `PendingChips`: AttachmentChip look (`--surf2`, `--r-tile`, 36px) with thumbnail, name, remove `IconButton`.
  - `ModelPicker`: the menu becomes core `Menu` with `MenuItem checked` per model and a `Segmented` thinking row; keep its tests' behaviour (Escape, outside click, disabled while busy).
  - `Composer`: `--raise` background, `--sh-card`, radius `--r-card`; buttons become `IconButton`.
  - Scroll area: the message list scrolls from anywhere in the chat pane, not only over the 720px text column. `.msgs` spans the whole pane (from the Sidebar's edge to the window's right edge on desktop, the full width on phones) and centres an inner 720px column; the scrollbar stays hidden as today. The composer, model chip and entity stage keep their 720px column.
  - Entity rule (L1): `ChatPage` sets `data-busy` on `.chat` while a turn runs; `.chat[data-busy="true"] .entity-stage { opacity: .4 }` and the docked entity has no motion. The visually hidden status line stays for screen readers.

- [ ] **Step 1: Write the failing test**

`ChatBusy.test.tsx` (render `ChatPage` with a mocked stream that stays in `thinking` after a user message, like the existing chat tests' helpers):
```tsx
test('while Ka works the ring is only in the activity row and the composer shows no status', async () => {
  const { container } = await startTurn('hello')
  const rings = container.querySelectorAll('.c-ring')
  expect(rings).toHaveLength(1)
  expect(rings[0].closest('.activity')).not.toBeNull()
  expect(screen.getByRole('textbox', { name: 'Message Ka' }).getAttribute('placeholder')).not.toMatch(/Thinking|Searching/)
  expect(container.querySelector('.chat')?.getAttribute('data-busy')).toBe('true')
})
```

- [ ] **Step 2: Run it to see it fail**

Run: `cd ui && npx vitest run src/features/chat/ChatBusy.test.tsx`
Expected: FAIL on `data-busy` (not set yet).

- [ ] **Step 3: Move the chat pieces onto core** per Interfaces. Delete the old CSS each piece used: `.card.approval*`, `.eyebrow`, `.decided*` (restyled in core terms), `.toolline button`, `.feedback*`, `.codewrap`, `.code-copy`, `.att-chip*`, `.pop*`, `.edit-strip` look, `.user > .edit-msg`, `.md pre` look, `.composer::before` look. Keep layout rules the chat still needs (positions of composer, chips, model chip, entity stage).

- [ ] **Step 4: Run the checks and the browser check.** Expected: tests pass; a live turn shows one ring, in the ActivityRow under the message; the docked entity is dim and still; the ApprovalCard has no border; the wheel over the empty space left and right of the chat column scrolls the messages.

- [ ] **Step 5: Update the docs and commit**

```bash
git add ui/src context/flows context/design
git commit -m "feat(ui): chat pieces on core; one ring per turn"
```

---

### Task 6: Settings, Activity, sign-in and onboarding on core

**Files:**
- Modify: `ui/src/features/settings/{SettingsPage,GoogleSection}.tsx`, `ui/src/features/activity/ActivityPage.tsx`, `ui/src/features/auth/{AuthFrame,LoginPage,SignupPage,WelcomePage}.tsx`, `ui/src/features/onboarding/{OnboardingPage,StepBasics,StepDocuments,StepSources,StepMemory,StepSend}.tsx`, `ui/src/lib/strings.ts`, `ui/src/styles.css`
- Test: adapt `features/auth/routes.test.tsx` selectors only; new `ui/src/features/auth/AuthFrame.test.tsx`
- Docs: `context/flows/settings.md`, `context/flows/activity.md`, `context/flows/login.md`, `context/flows/intake.md`, `context/flows/google.md`

**Interfaces:**
- Consumes: `PageHeader`, `Section`, `SettingRow`, `Switch`, `Select`, `Field`, `Input`, `Textarea`, `Button`, `ButtonLink`, `Card`, `Row`, `Tile`, `Notice`, `Loading`, `EmptyState`, `c-bleed`.
- Produces (look only):
  - Settings: each section a `Section` holding a `Card` of `SettingRow`s; Models rows show the model name as text (read-only), not a disabled select; Google actions are `Button size="sm"` with busy labels ("Syncing", "Copying", "Disconnecting", "Saving").
  - Activity: `PageHeader`; `Loading` while loading; `EmptyState icon="list"` when empty; each day a `Section` with a `Card` of rows (time as meta, a small Tile by kind: `loop` for jobs, `check` for approvals, `info` otherwise).
  - AuthFrame: submit is `Button kind="primary" busy={busy} busyLabel={S.auth.wait}` (today "One moment…"); `formerr` becomes `Notice tone="error"`.
  - WelcomePage: `ButtonLink` for Create account (primary) and Sign in (secondary).
  - Onboarding: `Field`/`Input`/`Textarea`/`Select`, `.obstack` gains `c-bleed`, Back/Continue are `Button`, "Skip for now" is `Button kind="quiet"`, the dropzone is a dashed `Card`-radius box, document and source lists use `Row`, failures use `Notice tone="error"`. StepSend's KaRing stage is unchanged.

- [ ] **Step 1: Write the failing test**

`AuthFrame.test.tsx`:
```tsx
test('the sign-in button shows the busy rule while signing in', () => {
  renderFrame({ busy: true, submit: 'Sign in' })
  const b = screen.getByRole('button', { name: /One moment/ })
  expect(b.getAttribute('aria-busy')).toBe('true')
  expect(b.querySelector('.c-ring')).not.toBeNull()
})
```

- [ ] **Step 2: Run it to see it fail**

Run: `cd ui && npx vitest run src/features/auth/AuthFrame.test.tsx`
Expected: FAIL, no ring inside the button.

- [ ] **Step 3: Move the four areas onto core.** Delete the old CSS they used: `.settings*`, `.srow*`, `.stext*`, `.morerow*`, `.pick`, `button.slim`, `.switch*` (now in core), `.log*`, `.day*`, `.formerr`, `.field*` (now `c-field`), `.check*` (now core), `.dropzone`, `.srcrow`, `button.next`, `.linkbtn` (where replaced), `a.primary`, `a.secondary`, `.btnlink`, `.gids`, `button.primary`, `button.secondary` (only when no user remains anywhere).

- [ ] **Step 4: Run the checks and the browser check.** Expected: tests pass; onboarding Basics fields show their full border and focus ring at phone width; Settings switches and model rows read clearly in both themes.

- [ ] **Step 5: Update the docs and commit**

```bash
git add ui/src context/flows
git commit -m "feat(ui): settings, activity, sign-in and onboarding on core"
```

---

### Task 7: Loops page redesign

**Files:**
- Modify: `ui/src/features/loops/{LoopsPage,RunList}.tsx`, `ui/src/lib/strings.ts`, `ui/src/styles.css` (delete `.card.loop`, `.loops` rules)
- Create: `ui/src/features/loops/TaskRow.tsx`, `ui/src/features/loops/NewTaskForm.tsx`
- Test: `ui/src/features/loops/TaskRow.test.tsx` (existing `loops.test.ts` stays)
- Docs: `context/flows/loops/index.md`

**Interfaces:**
- Consumes: `PageHeader`, `Row`, `Tile`, `Chip`, `Button`, `IconButton`, `Menu`, `MenuItem`, `MenuSeparator`, `Card`, `Field`, `Input`, `Textarea`, `Select`, `Checkbox`, `Notice`, `Loading`, `EmptyState`; `useLoops()` unchanged (`list`, `create`, `update`, `remove`, `run`, `runningId`).
- Produces:
  - `TaskRow({ t: LoopTask; now: Date })`: Tile `loop` (lapis when `status === 'active'`, grey otherwise); name; meta `describeTrigger(t.trigger) · next: nextRunLabel(t, now) · last: status or never`; Chip (sage "Active" or grey "Paused") plus a lapis "Shadow mode" Chip when `t.mode === 'shadow'`; `Button size="sm" icon="play" busy={running} busyLabel="Running"` "Run"; ⋯ `Menu` (label `${t.name} actions`): Pause/Resume, Allow direct writes / Back to shadow mode (keeps the `window.confirm` for going direct), Show runs / Hide runs, separator, Delete (danger, `window.confirm`, absent when `t.kind === 'builtin'`). Show runs opens a panel under the row: brief (agent tasks), "N approved, M rejected" and the could-go-direct hint, `RunList`. Errors: `Notice tone="error"` in the panel (panel opens on error).
  - `NewTaskForm({ onDone: () => void })`: today's fields and validation in a `Card as="form"`, Cancel (quiet) and "Save task" (primary, busy "Saving"); `onDone` after a successful save.
  - `LoopsPage`: `PageHeader` with `Button kind="primary" icon="plus"` "New task" toggling the form above the list; `Loading` while the list loads; `EmptyState icon="loop"` when there are no tasks.
  - `RunList`: rows with time, status Chip (sage ok, `err` failed, grey otherwise), reason, and "N model, N tool, $X" meta; `S.loops.noRuns` when empty. Remove the unstyled `.runs` and `.mono` classes.

- [ ] **Step 1: Write the failing test**

```tsx
test('a built-in task has no Delete in its menu; a made task does', () => {
  renderRow(builtinTask)
  fireEvent.click(screen.getByRole('button', { name: 'Statement import actions' }))
  expect(screen.queryByRole('menuitem', { name: 'Delete' })).toBeNull()
  cleanup()
  renderRow(madeTask)
  fireEvent.click(screen.getByRole('button', { name: 'Job digest actions' }))
  expect(screen.getByRole('menuitem', { name: 'Delete' })).toBeTruthy()
})
```

- [ ] **Step 2: Run it to see it fail**

Run: `cd ui && npx vitest run src/features/loops`
Expected: FAIL, `./TaskRow` not found.

- [ ] **Step 3: Build `TaskRow`, `NewTaskForm` and the page** per Interfaces; delete the old `Task` and inline form from `LoopsPage.tsx`.

- [ ] **Step 4: Run the checks and the browser check.** Expected: tests pass; the page shows compact rows; the menu works by mouse and keyboard; Run shows the busy ring.

- [ ] **Step 5: Update the docs and commit**

```bash
git add ui/src context/flows
git commit -m "feat(ui): compact Loops page with a task menu and a hidden new-task form"
```

---

### Task 8: Cleanup sweep, strings and final sheet check

**Files:**
- Modify: `ui/src/styles.css`, `ui/src/lib/strings.ts` and every `.tsx` that still holds visible text, `context/design/components.html`, `context/design/index.md`, `context/flows/pwa.md` (styles.css split), `context/issues/tracker.md`
- Test: `ui/src/core/sheet.test.ts` gains one check

**Interfaces:**
- Consumes: everything above.
- Produces: no dead CSS, no duplicate components, all page text in `strings.ts`.

- [ ] **Step 1: Write the failing test** (add to `sheet.test.ts`):
```ts
test('every class rule in styles.css and core CSS is used by some component', () => {
  const used = classNamesInSources('ui/src')            // className="…", className={`…`}, classList, querySelector
  const defined = classSelectorsIn(['ui/src/styles.css', ...coreCss])
  expect(defined.filter((c) => !used.has(c) && !ALLOWED_DYNAMIC.has(c))).toEqual([])
})
```
`ALLOWED_DYNAMIC` lists classes set only at runtime (for example `leaving`, `in`, `out`, `arrive`), each with a comment saying where.

- [ ] **Step 2: Run it to see it fail**

Run: `cd ui && npx vitest run src/core/sheet.test.ts`
Expected: FAIL, listing old classes no component uses.

- [ ] **Step 3: Delete every listed rule**, then any component, helper or icon left with no importer (check with `grep -rn` and `npx tsc -b`). Move the remaining visible text from pages into `strings.ts` (Settings labels, Pending text, Loops text, onboarding and auth copy) and update the header comment of `strings.ts` to say it holds every screen's text.

- [ ] **Step 4: Final sheet pass**: open `context/design/components.html` next to the running app (throwaway server) and fix any block that no longer matches the shipped component; `sheet.test.ts` passes.

- [ ] **Step 5: Log the work in the tracker**: KA-063 (cut field edges) and KA-062 (ring placement) point to this branch as the full fix; add a new entry for the inconsistent cards and loading states, set to fixed with this branch.

- [ ] **Step 6: Run every check**

Run: `cd ui && npx vitest run && npx tsc -b && npm run lint && npm run build` and `cd .. && uv run pytest -q`
Expected: all pass (Python untouched, run once to confirm).

- [ ] **Step 7: Commit**

```bash
git add ui/src context
git commit -m "chore(ui): remove dead styles and components; all screen text in strings.ts"
```

---

### Task 9: Real-app screenshots in the component sheet

Owner request (19 Dec): each section row of `context/design/components.html` ends, at its right, with a screenshot of the real app showing that section's components, so the owner sees the sheet and the shipped look side by side. Whenever core or the sheet changes, the agent retakes the screenshots.

**Files:**
- Create: `scripts/ui_shots.py`, `scripts/ui_demo_data.py`, `context/design/shots/<section>-<theme>.png` (one per section row, dark and light)
- Modify: `context/design/components.html` (a right-hand `<figure class="shot">` per section row), `context/design/index.md` (how to retake), `AGENTS.md` (UI bullet), `ui/src/core/sheet.test.ts`, `pyproject.toml` (dev group)
- Test: `ui/src/core/sheet.test.ts` gains one check; `tests/scripts/test_ui_demo_data.py`

**Interfaces:**
- Consumes: the finished UI from Tasks 1 to 8; `Db` methods in `server/store/db.py` for seeding; `ka serve`.
- Produces:
  - `scripts/ui_demo_data.py`: `seed(data_dir: Path) -> DemoLogin` builds a fresh data folder with one demo account (generated password, returned, never printed or written to the repo) and generic made-up content only: two chats (one with a finished turn that used web search and a code block, one with an approval), one memory, one record-change and one statement card in Pending, two scheduled tasks (one active, one paused) with runs, a day of Activity. No text from real data, ever: the repo must hold no personal data, and screenshots are committed.
  - `scripts/ui_shots.py`: seeds a scratch folder (under the system temp dir), starts `uv run ka serve --port <free port>` with a scratch `KA_CONFIG` pointing at it, signs in through the API, then drives the installed Google Chrome through Playwright (`chromium.launch(channel="chrome")`, no browser download) at 1280x800 for desktop sections and 390x844 for phone-only sections, in dark and light. It saves one element- or region-clipped PNG per section to `context/design/shots/`, stops the server and deletes the scratch folder. Section map (name, route, region): `controls` Settings page body; `cards` Pending with a memory card; `rows` Loops page list; `menus` Loops ⋯ menu open; `nav` desktop Sidebar; `nav-phone` phone top bar with the drawer open; `chat` chat with the finished turn and its open ActivityRow; `notices` onboarding step with an error Notice; `loading` the Loops Run button busy (request held open by the script). Exit code non-zero if any section fails.
  - Dev dependency: `playwright` in the `dev` group of `pyproject.toml` (Apache-2.0, dev only, never shipped; uses the system Chrome, so no browser download). Ruling: this is the one exception to "no new dependencies", which covered the shipped UI — cost if wrong: one dev package.
  - Sheet: each section row is a grid `minmax(0, 1fr) clamp(260px, 32%, 420px)`: components left as today, a `<figure class="shot" data-shot="<section>">` right with `<img>` for the current theme (the theme switch swaps `-dark`/`-light`) and a caption naming the screen. Images scale with `width: 100%; height: auto`, radius `--r-card`, `--sh-card`; on narrow windows the figure drops below the components. The tokens section has no shot.
  - Rule in `AGENTS.md` UI bullet: "When `ui/src/core/` or the sheet changes, run `uv run python scripts/ui_shots.py` and commit the new screenshots with the change."

- [ ] **Step 1: Write the failing tests**

`sheet.test.ts`:
```ts
test('every section shot named in the sheet exists for both themes', () => {
  const shots = [...sheet.matchAll(/data-shot="([a-z-]+)"/g)].map((m) => m[1])
  expect(shots.length).toBeGreaterThanOrEqual(8)
  const missing = shots.flatMap((n) => ['dark', 'light'].map((t) => `${n}-${t}.png`)).filter((f) => !existsSync(join(SHOTS, f)))
  expect(missing).toEqual([])
})
```
`tests/scripts/test_ui_demo_data.py`:
```python
def test_demo_data_has_every_screen_and_no_real_text(tmp_path):
    login = seed(tmp_path)
    db = open_db(tmp_path, login.username)
    assert len(db.list_conversations()) == 2 and db.list_pending() and db.list_loops()
    assert login.password not in (tmp_path / "config.yaml").read_text()
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd ui && npx vitest run src/core/sheet.test.ts` and `uv run pytest tests/scripts -q`
Expected: FAIL (no `data-shot` blocks; `scripts.ui_demo_data` missing).

- [ ] **Step 3: Build the seed, the capture script and the sheet figures** per Interfaces. `uv sync` after adding the dev dependency.

- [ ] **Step 4: Run `uv run python scripts/ui_shots.py`**, open `context/design/components.html` from disk, and check every row shows its screenshot at the right in both themes and the sheet still reads well at 1280 and 800 wide.
Expected: script exits 0 and writes 18 PNGs (9 sections x 2 themes); the sheet test passes.

- [ ] **Step 5: Run every check** (Global Constraints) plus `uv run pytest -q` and `uv run ruff check .`.

- [ ] **Step 6: Commit**

```bash
git add scripts context/design AGENTS.md pyproject.toml uv.lock ui/src/core/sheet.test.ts tests/scripts
git commit -m "feat(design): component sheet shows real-app screenshots per section, retaken by a script"
```
