# Flow: settings

**Summary.** `GET /api/settings` returns the model for each task category (provider and model name only) feature flags from `config.yaml`, and `voice_ready` (an `OPENAI_API_KEY` or a local `voice.base_url` is set, so the chat shows the mic). The screen follows the design's rows: Models (each task category with its model name as read-only text), Connected accounts, Features (each flag with a plain label and a switch), Appearance, Loops (a Pause all loops switch, `PUT /api/loops/paused`), and More (Go through setup again; Sign out, showing the username, `POST /api/auth/logout`). The Activity log is no longer here: it is a Sidebar item (see [login](login/shell-and-sidebar.md)). Only the theme (stored in the browser), the loops switch, sign-out and, with flag `google`, the Google actions and the account's own Drive folder and Sheet ids (`PUT /api/google/settings`) change anything here; model names and flag switches show the state and say "Set in config.yaml" (a hover hint on the switch, and a hidden note the switches point to for screen readers). With flag `google` on, Connected accounts has a Google row (Connect, Disconnect, or Reconnect only when the error says `Reconnect Google`), a Drive statements row with Sync now and skipped files, and a Sheet copy row with Copy now (see [google.md](google/index.md)).

## In the UI

Every section is a `Section` holding a `Card` of `SettingRow`s (`ui/src/core`); links such as Scheduled tasks and Go through setup again are rows with a chevron. The Google actions (Connect, Reconnect, Disconnect, Sync now, Copy now, Save) are small `Button`s: while one runs it shows its verb ("Disconnecting", "Syncing", "Copying", "Saving") and the others wait. The Drive folder and Sheet ids are `Field`s in a card of their own, and the outcome of an action appears below as a `Notice`.

## Model routing

The response also has `routing` (null unless `ka serve` set it): the `model_mode` it booted with, the local model and address in use, the local servers found at boot, and per job how many calls fell back to the vendor model since boot, with the last reason (`AdapterError` text only, never keys or provider replies). See [config](config.md#local-model-mode).

When the mode is not `vendor`, the screen adds a read-only Local models section under Models with these rows. In `local_first` the Models rows above it show the vendor models it falls back to; in `local_only` they are hidden.

## Why this way

- **Read-only.** A UI write to `config.yaml` can break startup. Editing stays in the file.
- **Allow-list response.** Only provider, model and flags are returned, never keys or paths.

## Failure cases

| Case | Result |
|---|---|
| `localStorage` blocked | theme works until reload |
| Sign out fails | the button comes back and an error Notice shows the readable text (`errorText`) |

Source: `server/api/settings.py`, `ui/src/features/settings/*`, `ui/src/lib/theme.ts`

Interview questions: [settings.interview.md](interview/settings.interview.md)
