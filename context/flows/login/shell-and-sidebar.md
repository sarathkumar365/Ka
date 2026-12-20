# Flow: signed-in shell and sidebar

Part of [accounts, sign-up and login](index.md). The frame every signed-in screen sits in.

Signed-in screens sit in the `Shell` (`ui/src/app/Shell.tsx`): from 900px up (`useWide`, a live `matchMedia`) a fixed 272px `Sidebar` (`app/Sidebar.tsx`) beside the page; below that a top bar with a menu button, the Ka wordmark, a New chat button and the Pending button, and the same Sidebar as a drawer with a scrim, closed after any navigation. The Sidebar lists New chat, `NavItem`s for Pending (with its count), Loops and Activity, the chat list (This week, Earlier), and Settings with the username at the foot. Exactly one element carries `data-pending-bell`: the Sidebar's Pending item when wide, the top bar's Pending button on phones; the onboarding ring flies to its `.c-badge`. Pressing the top-bar Pending button while on Pending returns to the last chat. While the session status loads the Shell shows `Loading`.

## Keyboard and focus

On a phone the drawer closes on Escape, on a tap of the scrim and after any navigation. Opening it moves focus to the first link in the nav and hides the page behind it from Tab (`inert`); closing returns focus to the menu button, held by a ref so a new top-bar button cannot take it. Resizing across 900px resets the drawer to closed. The scrolling list clips sideways, so a link's focus ring is drawn inside it (`.c-nav:focus-visible`, `outline-offset: -2px`).

## Why this way

- **One `data-pending-bell`.** The onboarding ring flies to a single target, so only the visible Pending entry carries it.
- **New chat in the top bar too.** On a phone, opening the drawer to start a chat was an extra tap. Both buttons call `useNewChat` (`app/newChat.ts`, which goes to `/chat`), so they cannot drift.
- **Sidebar in `app/`, not `core/`.** It knows routes and queries; `NavItem` and the CSS are drawn in `context/design/components.html`.

Source: `ui/src/app/Shell.tsx`, `ui/src/app/Sidebar.tsx`, `ui/src/app/newChat.ts`, `ui/src/app/useWide.ts`, `ui/src/app/shell.css`
