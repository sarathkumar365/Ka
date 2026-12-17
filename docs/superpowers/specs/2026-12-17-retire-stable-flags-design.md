# Retire nine stable flags, and a new chat headline

Short design (small change). Approved by the owner in chat on 17 Dec 2026.

## Intent

`AGENTS.md` says to remove a flag once its feature is stable. Nine features are on every day and
the owner wants them always on, with no switch: `web_ui`, `intake`, `nightly_extraction`,
`category_suggestions`, `loops`, `voice`, `voice_wave`, `feedback`, `attachments`. The owner also
wants the empty chat's headline replaced with a generic "Hello world".

## Goals

- Every check on the nine flags is gone; each feature behaves as it does today with its flag on.
- The nine names are deleted from the code base entirely: no `FLAGS` entry, no `REMOVED_FLAGS`
  entry, no `is_on` call. The features are wired straight in. A stale line in a config falls
  under the existing unknown-flag check; the owner keeps them out of `config.yaml`.
- The owner's private `config.yaml` and `config.example.yaml` lose the nine lines in the same step,
  so Ka still starts.
- Loops: the old Drive job that ran only with `google` on and `loops` off is deleted, and so is
  the `loops_on` parameter of `run_task`. The stop switch in Settings (`loops_paused`) stays.
- Voice (executor's call, owner did not object): the mic shows only when `OPENAI_API_KEY` is set.
  `/api/settings` gains `voice_ready: bool`.
- Settings no longer lists the nine; it still lists `google`, `web_search`, `movies`, `tracing`,
  `local_models`, `open_signup`.
- The empty chat (onboarding done) shows `Hello world` instead of
  `Ask about your profile, your career or your money.` The "Ka doesn't know you yet" state is
  unchanged.

## Non-goals

- Turning `web_search`, `movies`, `tracing` or `google` into checks on their keys or sign-in.
- Any change to what the nine features do.

## Approaches

1. **Delete the names outright and wire the features straight in** (picked by the owner: "no need
   for REMOVED_FLAGS, just remove them completely from code base and unwire the dependency").
2. Retire to `REMOVED_FLAGS` with a message, as `private_routing` was. Rejected by the owner.
3. Keep the flags, default them on. Rejected: leaves dead off-paths and tests, against `AGENTS.md`.

## Left to the builder

Which off-path tests to delete versus rewrite; doc wording.
