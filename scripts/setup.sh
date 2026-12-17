#!/usr/bin/env bash
# First-time setup for Ka on a fresh machine (macOS or Linux).
# Safe to run again: every step checks first and only does what is missing.
#
#   ./scripts/setup.sh                 data repo at ~/ka-data
#   KA_DATA=/srv/ka-data ./scripts/setup.sh
#
# It never overwrites config.yaml, .env or an existing data repo.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATA="${KA_DATA:-$HOME/ka-data}"
PORT="${KA_PORT:-8000}"
NODE_MAJOR=22

# Colour and live progress only on a terminal; NO_COLOR turns colour off.
TTY=''
[ -t 1 ] && TTY=1
if [ -n "$TTY" ] && [ -z "${NO_COLOR:-}" ]; then
  BOLD=$'\033[1m' DIM=$'\033[2m' RED=$'\033[31m' GREEN=$'\033[32m' YELLOW=$'\033[33m'
  CYAN=$'\033[36m' RESET=$'\033[0m'
else
  BOLD='' DIM='' RED='' GREEN='' YELLOW='' CYAN='' RESET=''
fi
STEPS=9

say() { printf '\n%s[%s/%s]%s %s%s%s\n' "$CYAN" "${1%%.*}" "$STEPS" "$RESET" "$BOLD" "${1#*. }" "$RESET"; }
ok() { printf '  %sok:%s %s\n' "$GREEN" "$RESET" "$*"; }
skip() { printf '  %sskipped%s%s\n' "$YELLOW" "$RESET" "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }
die() { printf '\n%serror:%s %s\n' "$RED" "$RESET" "$*" >&2; exit 1; }

# run "label" command...: spinner, elapsed time and the command's latest output line.
# The full output is shown only if the command fails. Not for commands that may ask for input.
CHILD=''
LOG=''
cleanup() {
  [ -z "$CHILD" ] || kill "$CHILD" 2>/dev/null || true
  [ -z "$LOG" ] || rm -f "$LOG"
}
trap cleanup EXIT
trap 'printf "\n"; exit 130' INT TERM

run() {
  local label="$1" start=$SECONDS status=0 i=0 frames='|/-\' last cols
  shift
  if [ -z "$TTY" ]; then
    printf '  running: %s\n' "$label"
    ("$@") || die "$label failed"
    ok "$label ($((SECONDS - start))s)"
    return
  fi
  LOG="$(mktemp)"
  "$@" >"$LOG" 2>&1 </dev/null &
  CHILD=$!
  while kill -0 "$CHILD" 2>/dev/null; do
    cols=$(($(tput cols 2>/dev/null || echo 80) - ${#label} - 16))
    [ "$cols" -gt 0 ] || cols=0
    last="$(tail -n 1 "$LOG" | tr -d '[:cntrl:]')"
    printf '\r\033[K  %s%s%s %s %s%3ss %s%s' "$CYAN" "${frames:i++%4:1}" "$RESET" "$label" \
      "$DIM" "$((SECONDS - start))" "${last:0:cols}" "$RESET"
    sleep 0.2
  done
  wait "$CHILD" || status=$?
  CHILD=''
  printf '\r\033[K'
  if [ "$status" -ne 0 ]; then
    tail -n 30 "$LOG" >&2
    die "$label failed (exit $status)"
  fi
  rm -f "$LOG"
  LOG=''
  ok "$label ($((SECONDS - start))s)"
}
in_ui() { cd "$ROOT/ui" && exec "$@"; }

case "$(uname -s)" in
  Darwin) OS=mac ;;
  Linux) OS=linux ;;
  *) die "unsupported system $(uname -s); use macOS or Linux" ;;
esac

linux_install() {
  if have apt-get; then sudo apt-get update -qq && sudo apt-get install -y -qq "$@"
  elif have dnf; then sudo dnf install -y -q "$@"
  else die "no apt-get or dnf; install $* yourself and run again"
  fi
}

say "1. Basic tools ($OS)"
for tool in git curl; do
  if have "$tool"; then ok "$tool"
  elif [ "$OS" = mac ]; then die "$tool missing; run 'xcode-select --install' and run again"
  else linux_install "$tool"; ok "$tool installed"
  fi
done

say "2. uv and Python 3.13"
if ! have uv; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
ok "uv $(uv --version | cut -d' ' -f2)"
run "Python 3.13" uv python install 3.13

say "3. Node $NODE_MAJOR or newer"
node_ok() { have node && [ "$(node -p 'process.versions.node.split(".")[0]')" -ge "$NODE_MAJOR" ]; }
if ! node_ok; then
  if [ "$OS" = mac ]; then
    have brew || die "Node missing and no Homebrew; install Homebrew (https://brew.sh) and run again"
    brew install node
  elif have apt-get; then
    curl -fsSL "https://deb.nodesource.com/setup_${NODE_MAJOR}.x" | sudo -E bash -
    sudo apt-get install -y -qq nodejs
  else
    linux_install nodejs npm
  fi
  node_ok || die "Node $(node -v 2>/dev/null || echo missing) is older than $NODE_MAJOR"
fi
ok "node $(node -v)"

say "4. Python packages and the web UI"
cd "$ROOT"
run "Python packages" uv sync
run "UI packages (can take minutes)" in_ui npm ci --loglevel=http --no-audit --no-fund
run "UI build into ui/dist" in_ui npm run build

say "5. Data repo at $DATA"
if [ -d "$DATA" ]; then
  ok "exists, left as it is"
else
  mkdir -p "$DATA/local"
  cd "$DATA"
  # Personal files are created under users/<you>/ when you make your account in onboarding.
  printf 'local/\n.DS_Store\n.ka.lock\n' > .gitignore
  touch local/denylist.txt
  git init -q
  git add -A
  git -c user.name=Ka -c user.email=ka@localhost commit -q -m "data: empty Ka data repo"
  cd "$ROOT"
  ok "created and committed"
fi
# Ka commits every approved change here; a fresh machine often has no git identity.
if ! git -C "$DATA" config user.email >/dev/null; then
  git -C "$DATA" config user.name Ka
  git -C "$DATA" config user.email ka@localhost
  ok "git identity for the data repo set to Ka"
fi

say "6. config.yaml"
if [ -f config.yaml ]; then
  ok "exists, left as it is"
else
  cat > config.yaml <<EOF
data_repo: $DATA
flags:
  google: false
ui_hosts: []  # filled in by this script when Tailscale is running
models:
  # one per task category; a category left out uses chat (see config.example.yaml)
  chat: {provider: openai, model: "gpt-5.4-mini"}  # key: OPENAI_API_KEY in .env
EOF
  ok "created"
fi
ok "note: Ka reads each day's chats overnight to suggest facts, and suggests categories after each import; both call your models and wait for your approval in Pending"

say "7. .env"
if [ -f .env ]; then
  ok "exists, left as it is"
else
  cp .env.example .env  # key names only; values are pasted by you
  chmod 600 .env
  ok "created with empty keys"
fi

say "8. Tailscale (optional)"
if [ -n "${KA_SKIP_TAILSCALE:-}" ]; then
  skip ": KA_SKIP_TAILSCALE is set"
elif have tailscale && tailscale status >/dev/null 2>&1; then
  TS="$(tailscale status --json)"
  HOST="$(printf '%s' "$TS" | uv run python -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')"
  HTTPS="$(printf '%s' "$TS" | uv run python -c 'import json,sys; print("yes" if json.load(sys.stdin).get("CertDomains") else "")')"
  uv run python - "$HOST" <<'EOF'
import sys
from pathlib import Path
from ruamel.yaml import YAML

yaml = YAML()
path = Path("config.yaml")
cfg = yaml.load(path.read_text())
hosts = cfg.setdefault("ui_hosts", [])
if sys.argv[1] not in hosts:
    hosts.append(sys.argv[1])
    yaml.dump(cfg, path)
EOF
  ok "ui_hosts has $HOST"
  # Without HTTPS on the tailnet, `tailscale serve` stops and waits for a browser prompt.
  if [ -z "$HTTPS" ]; then
    skip " serve: turn on HTTPS in the Tailscale admin page (DNS tab), then run again"
  elif tailscale serve --bg "$PORT" </dev/null >/dev/null 2>&1; then
    ok "phone URL: https://$HOST"
  else
    skip ": tailscale serve failed; run \"tailscale serve --bg $PORT\" to see why"
  fi
else
  skip ": Tailscale not installed or not logged in; the phone step can wait"
fi

say "9. Check"
uv run ka check
missing=$(grep -E '^[A-Z_]+=$' .env | cut -d= -f1 | tr '\n' ' ' || true)
if [ -n "$missing" ]; then
  printf '\n%sNext:%s paste your keys into %s/.env (%s), then start Ka:\n' "$YELLOW" "$RESET" "$ROOT" "$missing"
else
  printf '\n%sReady.%s Start Ka:\n' "$GREEN" "$RESET"
fi
printf '  %scd %s && uv run ka serve --port %s%s\n' "$BOLD" "$ROOT" "$PORT" "$RESET"
