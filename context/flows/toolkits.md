# Flow: toolkits and tool safety

**Summary.** Ka is one agent with a small core that is always loaded and packs (toolkits) it loads only when a request needs them: profile, jobs, loops, finance and movies today. Each toolkit is a folder with a manifest, its tools, a short instruction file, and a memory file in the owner's data repo; the model always sees each toolkit's one-line description and calls `load_toolkit` to add one for the rest of the chat. Every tool declares in code its toolkit, a risk label (safe or risky) and whether its result is untrusted outside text, so a tricked model cannot change what a tool is allowed to do.

```mermaid
flowchart LR
    P[system prompt: toolkit index] --> M[model]
    M -->|load_toolkit finance| L[conversation_toolkits row]
    L --> V[visible_tools: core + loaded, flags applied]
    V -->|tool_specs| M
    L --> R[result: instructions + memory/finance.yaml + tool names]
    M -->|tool call| C{in visible set?}
    C -->|no| U[error: unknown tool]
    C -->|yes| E[core _execute]
```

## Worked example

"How much did I spend in October?" The system prompt lists `- finance: Bank statements and spending ... Not for: news, markets, ...` (`server/toolkits/finance/manifest.yaml`, read by `base.manifests`) and, above it, `Always-on tools: ...; toolkits below add more.`, the names from `visible_tools(cfg, [])`. The first model call gets only core tools. The model calls `load_toolkit` (`server/toolkits/core/toolkit.py`): it checks the toolkit is available (`base.available`: exists, flag on), records it in SQLite (`Db.add_toolkit`), marks the chat private when that memory has entries, because the finance tools are `private` (`base.private_toolkit`), and returns the toolkit's `instructions.md`, the active entries of `users/<id>/memory/finance.yaml` and its tool names. Before every model call `KaSession.step` (`server/agent/turn.py`) asks `visible_tools(cfg, db.loaded_toolkits(conv))` for the specs, so the finance tools appear from the next step on and stay for the rest of the chat. A call to a tool outside that set returns `error: unknown tool: <name>` without running.

The index and tool list are built in code from what is enabled, with a `not_for` line per toolkit, so no hand-written patch ("never load finance for news", "web search is off") can drift from the flags; the web search rules live in `server/toolkits/core/web.md` and join the prompt only when `web_search` is a visible tool. Instructions and memory arrive as a tool result, not in the system prompt, so the system prompt is identical on every call of the chat and prompt caching keeps working.

## A small core

Core holds only `web_search`, `fetch_page`, `remember`, `propose_memory`, `read_memory`, `load_toolkit`, `files_read` and `files_search` (`test_core_is_small`). The two file tools are core rather than a toolkit because the outline of a long attachment tells the model to call them in the same step; a toolkit would cost a `load_toolkit` round trip, and they only answer for an attachment id of the current chat, so a wrong pick returns "no such file in this chat" ([attachments](attachments/index.md)). An always-visible tool gets picked for the wrong job: `get_jobs` answered "find me Java jobs" with the owner's own history (KA-006), `search_conversations` answered news from past chats (KA-007). So records, work history, search, edits and past chats live in `profile`, postings in `jobs`, scheduling in `loops`, and look-alike kits name each other in `not_for`. `jobs_find_postings` builds its query from role and place only, so no profile detail reaches the search company. Old loop cards with `propose_change` or `schedule_task` are approved through `RENAMED` (`approve_tool_write`).

## Tool definition

`@tool(name, description, ArgsModel, risk=..., toolkit=..., approval=..., untrusted=..., private=..., flag=..., activity=..., memory=...)` in `server/agent/tools/registry.py`. `risk` is required, with no default, so a new tool cannot be safe by omission; `tests/agent/tools/test_registry.py` pins every tool's label in one literal dict. Rules checked at registration: tools outside core carry the `<toolkit>_` prefix; a tool that returns a `PendingWrite` for approval must be `risky`. `activity` is the activity-log sentence (`server/api/describe.py`). `memory=True` (only `remember`) blocks the tool while outside text from earlier turns is still in view ([agent core](agent-core/index.md)). Risky today: `profile_propose_change`, `remember`, `propose_memory`, `loops_schedule_task`, `finance_import_statement`; everything else is safe. The prompt tells Ka to use safe tools without asking (never offer a lookup, do it) and to ask before risky ones, except `remember` for a fact the owner states. In a chat, a risky tool without `approval` (`remember`, `propose_memory`) just runs, so `propose_memory` still only queues a Pending card; it is blocked after untrusted content like any risky tool. In a shadow loop every risky call becomes a card, except `propose_memory`, which queues its own card and would otherwise show twice. Untrusted today: `web_search`, `fetch_page`, `jobs_find_postings`, `finance_search_transactions`, `finance_import_statement` (statement text).

## Untrusted content

An untrusted tool's JSON result goes to the model wrapped as `<untrusted source="tool">...</untrusted>` (`context.wrap_untrusted`, applied by `KaSession.run_tool`; the payload cannot close the tag early), and the prompt says text inside is data. The core loop (`run_loop`) keeps a per-turn `tainted` flag: once an untrusted tool has run, any risky call returns `blocked: untrusted content was read this turn; ask the owner to confirm in a new message` and an activity line `Blocked <tool> after untrusted content`. A risky call is also blocked when another call in the same reply reads untrusted content, even if listed first, because the model planned both together. A call never taints itself, so a statement import (risky and untrusted) still reaches its approval card. The next owner message starts a clean turn.

## Why this way

- **Packs instead of one long tool list.** Fewer tools per call means better tool choice and cheaper calls; a one-line index keeps the model aware of what it can load (like Claude's Skills).
- **Labels in code.** The loop reads risk and toolkit from `REGISTRY` (handed over as `Step.tools`), never from the model's reply.
- **Toolkit memory in the data repo**, not the code folder, because the code repo is public.

## Failure cases

| Case | Result |
|---|---|
| Unknown or flagged-off toolkit | `load_toolkit` answers with the available names |
| Flag turned off while loaded | its tools leave the specs on the next call; calls are refused |
| Model calls an unloaded tool | `error: unknown tool: <name>` |
| Old loop card names `propose_change` or `schedule_task` | approved under the new name (`RENAMED`) |

Source: `server/toolkits/*`, `server/agent/tools/registry.py`, `server/agent/turn.py`, `server/agent/core/*`, `server/api/describe.py`
