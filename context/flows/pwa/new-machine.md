# PWA: setting up a machine and running it

Part of the [PWA and phone access](index.md) flow.

## New machine

`scripts/setup.sh` sets up a fresh macOS or Linux box from a clone. Each step checks first and skips what exists: git and curl, uv with Python 3.13, Node 22+, `uv sync`, the UI build, an empty committed data repo at `~/ka-data` (or `KA_DATA`), `config.yaml`, an `.env` with empty key names, then `ka check`. It also says that nightly fact extraction and category suggestions call the models in the background, so a new owner is not surprised. It never overwrites `config.yaml`, `.env` or a data repo. The data repo gets a repo-local git identity because the writer commits every approval and a fresh box often has none. If Tailscale is logged in, the script adds the machine's tailnet name to `ui_hosts` and runs `tailscale serve`, but only when the tailnet has HTTPS on; without it `tailscale serve` waits for a browser prompt. `KA_SKIP_TAILSCALE=1` skips that step. On a terminal the slow steps (Python, packages, UI build) show a spinner, the seconds elapsed and the latest output line, and print the last 30 lines if they fail; piped output is plain, and `NO_COLOR` turns colour off. The script does not install a service, so Ka stops if the machine reboots or its terminal closes.


## Running and logs

`ka serve` sets up Python logging at INFO (`LEVEL logger: message`) on stderr. Ka's own lines (model fallbacks, transcription timings, job failures with tracebacks) and the scheduler's job runs are kept next to uvicorn's request log. `httpx` and `httpcore` stay at WARNING because they log every outgoing URL, search queries included. Run under a systemd user service with linger on, journald keeps all of it across reboots: `journalctl --user -u ka`. The service file lives outside this repo (`~/.config/systemd/user/ka.service`); `setup.sh` does not write it.
