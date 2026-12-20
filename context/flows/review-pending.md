# Flow: review pending

**Summary.** `ka pending` lists queued memories and intake cards (`approve ID` applies an intake card's selected lines as one commit, see [intake](intake/index.md)); `approve <id>` writes one to `memory/<toolkit>.yaml` (core facts in `memory/core.yaml`) as a validated git commit, `reject <id>` discards it. A memory has one `topic` and a topic holds one active entry: a card on a taken topic replaces that entry, in one commit that adds the new entry and retires the old with `replaced_by` pointing at the new id. Statement cards from Drive are listed but approved or rejected only in the web Pending screen.

```mermaid
flowchart LR
    L[ka pending] --> I{person}
    I -->|approve| A{replaces?}
    A -->|no| P[plan_change add memory] --> C[apply_change commit]
    A -->|yes| Q[plan_memory_replace: add + retire old] --> C
    I -->|reject| X[status rejected]
```

## Worked example

Pending 4: "Prefers hybrid roles", replaces M-0001. `approve_pending` calls `writer.plan_memory_replace`: it adds M-0002 (with the card's `topic`), retires M-0001 (`status: retired`, `replaced_by: M-0002`), validates the whole repo once and `apply_change` makes one commit. A card queued without `replaces` on a topic that has an active entry gets `replaces` set to that entry, at queue time and again at approval.

## Why this way

- **One commit, not two.** The schema allows one active entry per topic, so add-then-retire in two commits would fail validation between them. Cost: one small helper in `writer` instead of the plain patch.
- **Same writer as `remember`.** Dirty files, stale plans and validation behave identically everywhere.

## Failure cases

| Case | Result |
|---|---|
| A memory file has uncommitted edits | error, item stays pending |
| Item already handled or unknown id | error, exit 1 |
| Retire fails validation | nothing written, error names the reason |

Interview questions: [review-pending.interview.md](interview/review-pending.interview.md)

**Toolkit memory.** A memory card carries `toolkit` (default `core`); approval writes it to `memory/<toolkit>.yaml` with the same topic and replace rule, and `replaced_by` must point inside the same file. Ids share the one `M` counter, so they stay unique across files.
