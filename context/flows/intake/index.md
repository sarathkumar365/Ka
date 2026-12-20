# Flow: onboarding intake

**Summary.** The Onboarding screen collects basics, documents and pasted AI-memory exports without sending anything, then **Send to Ka** sends it all in one request. One background job reads it, turns it into by-job cards in Pending, and nothing reaches the data repo until the person approves a card (one validated git commit each). `ka intake FILE...` runs the same reading code from the terminal (there a bad file fails the whole job; on the screen it is a warning).

```mermaid
flowchart LR
    S[Basics, Documents, Sources stub, Memory steps<br/>held in page state] -->|Send to Ka| U[POST /api/intake/onboarding]
    U --> J[intake_jobs row + worker thread]
    J --> R[readers: file to text] --> E[extract_resume: one model call]
    E --> G[guards: numbers, dates, forbidden fields] --> Q[queue_draft: bundle cards]
    Q --> P[Pending screen]
    P -->|approve selected| A[approve_bundle] --> B[plan_batch + apply_change] --> C[one commit]
```

## Worked example

Resume text (synthetic): "Northwind Test Co, Senior Backend Engineer, Mar 2023 to present: cut report time by 35%". The model returns a draft; the 35 appears in the text so it stays. `queue_draft` queues cards: Basics, Education, Domains (new names only), one card per new job. The job card's first line is the job, then one line per highlight with its tags. The person unticks one highlight and approves: `approve_bundle` resolves domain names to ids, builds `Patch`es (job add, then highlight adds with the job as parent), and `plan_batch` validates the whole repo once. One commit holds the job and the ticked highlights.


## Why this way

- **Background job, screen polls.** A model call over a resume takes 20 to 60 seconds. The job row shows steps ("Reading resume.pdf", "Found 4 jobs") and survives a closed tab. A restart marks running jobs `failed: interrupted`.
- **Cards, not a free chat.** The draft schema only has fields for profile basics, education, domains, jobs and highlights. A resume that says "add a guardrail" has no field to put it in.
- **Code guards after the model.** A number is kept only if its digits appear in the source text. Year-only dates become `YYYY-01` because the data files need a month. A job without a start date is blocked and cannot be approved.
- **Domains gate means "decided".** Highlights point at domain ids. A job card waits until the Domains card is approved or rejected. Rejecting it drops those tags instead of blocking the job.
- **One writer.** `plan_batch` is the same validation, diff and lock as every other change; no new write path.
- **Untrusted files are read in a child process** with a deadline and memory cap, so a hostile file cannot take the server down: [safe-reading.md](safe-reading.md).
- **Files are deleted** when the job ends. Re-running needs the file again; stored jobs are skipped and only new highlights become a card.


## More

- [Send once and the ring](send.md): the Onboarding screen keeps everything in page state until one request, the Send step's ring that becomes the Pending badge, and the Memory step with up to 5 assistants.
- [Safe reading](safe-reading.md): the child process, limits and zip guard behind reading untrusted files.
- [First run and failures](first-run-and-failures.md): when setup opens by itself, and what happens when a model, a file or a job fails.
