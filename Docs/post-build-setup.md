# Post-build setup (owner)

Everything below needs your keys, accounts or judgment. Nothing here is required for the code to run; each item turns on one piece.

1. **Review and commit.** Done: the next-phase and multi-account work is committed on `main`.
2. **Keys in `.env`.** Names are in `.env.example`. Set now: `OPENROUTER_API_KEY`, `OPENAI_API_KEY`, `EXA_API_KEY`, `BRAVE_SEARCH_API_KEY`, `FIRECRAWL_API_KEY`. Still missing: `TMDB_API_TOKEN` (TMDB read access token), `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`.
3. **Models in `config.yaml`.** Migrate your old config first: startup now errors on removed keys and names the new one. Check slugs at https://openrouter.ai/api/v1/models, then use the layout in `config.example.yaml`.
   - `models.default` -> `models.chat` (main chat loop; keep `zdr`, `cache: true`, `fallbacks`).
   - `models.small` -> `models.extraction` (nightly memory job, page summaries) and `models.classification` (category suggestions, toolkit picking). Set both, usually to the same cheap model, `reasoning: off`.
   - `models.grader` -> `models.grading` (eval judge; must be a different family from `chat`).
   - New: `models.reasoning` (scheduled loops, multi-step research). Categories left out use `chat`, except `grading`.
   - Optional `models.local` (Ollama) for `ka chat --local` and `ka extract --local`.
   - Delete `private_models` and the flag `private_routing`: the private model route is gone, finance chats use `models.chat`. Startup errors if either is still there. Old `reasoning: medium` on the private entry goes on `models.reasoning` or `models.chat` as you prefer.
4. **First start (multi-account).** Nothing moves across from the old layout. Stop `ka serve`, delete `local/ka.db` and any root-level personal YAML in your data repo (the `data_repo` path in `config.yaml`) and commit that there, remove `google.drive_folder_id`/`sheet_id` from `config.yaml` (they are ignored now), then `uv run ka serve`, open the app, and use **Create account** on the home screen. Each person who signs up does the same. `uv run ka users list` shows the accounts; `uv run ka users reset-password NAME` sets a new password.
4b. **Google for other people.** In Google Cloud > OAuth consent screen, add each person as a test user (or publish the app). A Desktop OAuth client only accepts loopback callbacks, so for sign-in from a phone create a Web OAuth client, point `google.client_file` at it, and add the tailnet address callback as an authorised redirect URI: `https://<your-machine>.<tailnet>.ts.net/api/google/callback` (and `http://localhost:8000/api/google/callback` for local use). Each person then connects Google and enters their own Drive folder id and Sheet id in Settings.
5. **Langfuse (tracing and reply feedback).** Self-hosted on the home server, reached over Tailscale. Needs the `tracing` and `feedback` flags.
   - Checked 2026-11-27 against https://langfuse.com/self-hosting/deployment/docker-compose (page is v4): Docker Compose is for a single VM, with no HA, scaling or backup; minimum VM is 4 cores, 16 GiB RAM, 100 GiB disk (traces accumulate). 16 GB home server meets the RAM minimum, but nothing else heavy should share it. Recheck the page before you install; versions move.
   - a. On the server: `git clone https://github.com/langfuse/langfuse.git && cd langfuse`. Run the snippet on that docs page that generates `.env` with random secrets (never keep the default `CHANGEME` values). Then `docker compose up -d`.
   - b. Wait 2-3 minutes until `curl http://localhost:3000/api/public/health` says OK.
   - c. Reach it over Tailscale. Set `NEXTAUTH_URL` in Langfuse's `.env` to the address you will open (e.g. `http://<server>.<tailnet>.ts.net:3000`) before first start; changing it later needs a restart. Docker publishes ports past ufw, so do not expose 3000 or 9090 on the LAN or internet; allow them from the tailnet only.
   - d. Open the UI, **Sign up** (no default login), create an organisation and a project, then Settings > API Keys > create keys.
   - e. In Ka's `.env`: `LANGFUSE_PUBLIC_KEY=pk-lf-...`, `LANGFUSE_SECRET_KEY=sk-lf-...`, `LANGFUSE_BASE_URL=http://<server>.<tailnet>.ts.net:3000` (default is `http://localhost:3000`). Never commit `.env`.
   - f. In `config.yaml` set `tracing: true` and `feedback: true`. Restart `ka serve`.
   - g. **Hand checks (tick each):**
     - [ ] One chat turn shows as one trace, inside one session for that chat, with tool spans, model, tokens, cost and time.
     - [ ] Thumbs down on a reply shows as score `user-feedback = 0` on that trace (thumbs up is 1; changing the rating overwrites the score).
     - [ ] In Langfuse, filter scores `user-feedback = false`: the chat is listed. This is the review list; turn bad chats into eval cases by hand.
     - [ ] Notes on a private (finance) chat do not appear in the score comment, and its model, tool and turn spans carry no prompt or reply text.
     - [ ] Flags off or Langfuse stopped: chat still works.
   - Flow docs: `context/flows/tracing.md`, `context/flows/chat/feedback.md`. Tracker: KA-019.
6. **Web search.** Set `web_search: true`. Ask "is <a recent film> on Netflix in Canada?" and "how much did I spend in November?" (the second must not search).
7. **Movies.** Read TMDB's terms of use (they restrict using TMDB data with AI applications). Only then add `TMDB_API_TOKEN` and set `movies: true`.
8. **Loops.** Set `loops: true`. The built-in statement import runs in shadow mode: new Drive statements arrive as cards in Pending. Switch it to direct on the Loops screen once you trust it. Try "check my spending every Monday at 8" in chat: it asks before saving the task.
9. **Evals.** The first eval set exists (`tests/evals/cases.py`, `cases_issues.py`, `cases_style.py`); only live runs and judge calibration remain. No case is named for the September question yet: add one if `cases_issues.py` E-011b (food last month) does not cover it. Run `KA_LIVE_EVALS=1 uv run pytest tests/evals/test_live.py -m regression`, then `uv run python -m tests.evals.compare` after each prompt, model or tool change.
