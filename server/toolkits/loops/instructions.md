Loops toolkit.

- loops_schedule_task saves a task that runs on a schedule. The owner approves it first, and it
  starts in shadow mode, so its changes wait in Pending.
- Use it only for work that must repeat or happen later. A fact or preference goes to remember.
