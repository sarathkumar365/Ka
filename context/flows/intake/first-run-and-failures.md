# Intake: first run and failure cases

Part of the [onboarding intake](index.md) flow.

## First run

Opening the app on an empty setup starts on the Onboarding screen. `GET /api/onboarding/status` says `needed` while Ka knows nothing about the person: the data repo has no profile name, education, job or memory entry, and no sent onboarding is still running or waiting in Pending (`reason: "pending"`, so a reload after Send does not reopen setup). Statement cards and category or type suggestion cards do not count as waiting. It is read from the data, not a one-time flag: skipping, or rejecting every card, brings setup back on the next load. Finance rows do not count, since they say nothing about who the person is. The shell redirects every route except `/onboarding` while it is true, once per page load, so Skip, Open Pending, the bell and the sidebar keep working. The chat home shows a "Set up Ka" card while `needed` and a plain prompt otherwise; it has no suggestion pills. If the check cannot run (unreadable data repo, failing request) the app opens normally. Source: `server/api/onboarding.py`, `ui/src/features/onboarding/gate.ts`, `ui/src/app/Shell.tsx`.


## Failure cases

| Case | Result |
|---|---|
| Model returns invalid JSON twice, or a provider error | job `failed` with a readable message (a provider error, also the 503 when no model is set up, shows only the adapter's `user` copy, else "Something went wrong. Try again."; detail goes to the log), nothing queued, files deleted |
| Model invents a number | dropped; the job result says how many |
| Job approved before Domains is decided | 409 "approve or reject the Domains card first" |
| Same card approved twice | second call refused, written once (a lock plus the status check) |
| Unsupported, empty or over-10 MB file; more than 5 files | 400 with a reason; request over the size cap 413; no content-length 411; nothing saved |
| Hostile file (PDF or zip bomb, over 60 pages) | that file fails with "took too long to read", "ran out of memory", "too large when unpacked" or the page count; the server keeps answering |
| Bank statement PDF uploaded | skipped with a note to use the statement import |
| Server restart during a job | job `failed: interrupted`; a new upload is allowed |
| One of several memory sources fails | warning in the job result; the other sources are still queued |
| A document or a memory source fails in the onboarding send | warning on the summary; the rest is queued; the job fails only if nothing could be read |
| Send pressed twice, or another job running | 409; the button is disabled while sending |

Source: `server/intake/*`, `server/api/intake.py`, `server/api/pending.py`, `server/integrations/data_repo/writer.py` (`plan_batch`), `ui/src/features/onboarding/*`, `ui/src/features/pending/BundleCard.tsx`, `server/api/onboarding.py`, `ui/src/app/Shell.tsx`

Interview questions: [intake.interview.md](../interview/intake.interview.md)
