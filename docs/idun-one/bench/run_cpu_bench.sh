#!/usr/bin/env bash
# Run three llama.cpp CPU generation runs and print the tokens/s line.
# Usage: run_cpu_bench.sh MODEL [THREADS] [NEW_TOKENS] [PROMPT]
# LLAMA_CLI can point to a specific llama-cli binary (default: llama-cli from PATH).
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: $0 MODEL [THREADS] [NEW_TOKENS] [PROMPT]" >&2
  exit 2
fi

MODEL="$1"
THREADS="${2:-4}"
NEW_TOKENS="${3:-64}"
PROMPT="${4:-Explain in two sentences why a local triage agent should escalate uncertain network events to the cloud.}"

LLAMA_CLI="${LLAMA_CLI:-$(command -v llama-cli || true)}"

if [[ ! -x "$LLAMA_CLI" ]]; then
  echo "llama-cli not found; set LLAMA_CLI=/path/to/llama-cli" >&2
  exit 2
fi
if [[ ! -f "$MODEL" ]]; then
  echo "model not found: $MODEL" >&2
  exit 2
fi

for i in 1 2 3; do
  line="$("$LLAMA_CLI" -m "$MODEL" -t "$THREADS" -n "$NEW_TOKENS" \
    --no-display-prompt -p "$PROMPT" 2>&1 | grep -E '\[ Prompt:' | tail -1 || true)"
  if [[ -z "$line" ]]; then
    echo "run $i: no stats line (llama-cli output changed?)" >&2
    exit 1
  fi
  echo "run $i: $line"
done