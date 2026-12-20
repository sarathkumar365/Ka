# Chat: private chats

Part of the [chat](index.md) flow.

## Private chats

Every tool registered with `private=True` (finance tools and `import_statement`) marks the conversation private in `ka.db` (`private_conversations`) the moment it runs. Tools whose result only sometimes holds finance data mark it themselves through `ctx.mark_private()`: `profile_search` when a hit is in `accounts.yaml` or `rules/merchants.yaml`, `profile_search_conversations` when a snippet comes from a private chat, and `profile_propose_change` on accounts, merchant rules or type rules. Loading the finance toolkit, or reading its memory, marks the chat only when that memory has entries (`private_toolkit`: its tools are `private`), since that memory goes into the history. An attached file the finance parser recognises as a bank statement marks the chat private in the turn claim ([attachments](../attachments/index.md)). The model does not change: since 22 Nov (KA-014) every chat uses `models.chat`, and the separate private chain is gone. The marker still decides what leaves Ka: traces carry no content from a private chat (see [tracing](../tracing.md)), web search refuses personal details in its queries, and nightly extraction drops any item with a number from it.

- **Why per conversation, not per call.** Once amounts are in the history, every later call resends them, so the whole chat is treated as finance.
- **Why the private route went.** It doubled the model setup and failed whole chats when its one provider was down, while the chat model already runs on providers chosen per task. Per-category models replace it.
