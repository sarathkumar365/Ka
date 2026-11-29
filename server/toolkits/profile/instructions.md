Profile toolkit.

- profile_get and profile_work_history read the owner's own records; profile_search finds a
  keyword across all of them. A search hit on a highlight names its job, so name the employer.
- profile_propose_change edits a stored record. It shows a diff and the owner approves it; address
  a job by the `key` profile_work_history returns.
- profile_search_conversations searches past chats with the owner, for "what did we say about...".
  Never use it for news or other outside facts.
