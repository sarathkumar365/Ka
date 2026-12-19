# Interview: agent core

1. Why is the agent loop behind a `Session` protocol rather than taking the database and tracer as arguments, and how does the repo stop the boundary eroding?
2. A model reply calls a web fetch and a write in the same turn. Walk through why the write is blocked even though the fetch has not run yet, and why an untrusted risky tool does not block itself.
3. In a headless loop run nobody can approve. What does the core do with a risky call instead, and why does it still build the diff for an approval tool?
