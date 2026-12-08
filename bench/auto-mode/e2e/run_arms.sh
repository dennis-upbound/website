#!/bin/sh
# Runs arms of the real e2e under a hard Opus budget. Usage: E2E_BUDGET_USD=70 ./run_arms.sh sub-opus sub-mimo
# Needs the real proxy on 8790 (README, "The real run"). Arms run side by side; each stops starting
# runs once the key's Opus spend in logs/real-*.jsonl reaches E2E_BUDGET_USD. MAX_SAMPLES (default 6)
# is the concurrency per arm; E2E_OPUS_VIA=caller runs Opus on the Claude Code login (README).
cd "$(dirname "$0")"
: "${E2E_BUDGET_USD:?set E2E_BUDGET_USD}"
export E2E_BUDGET_USD HF_HUB_DISABLE_PROGRESS_BARS=1
for arm in "$@"; do
  caffeinate -i .venv/bin/inspect eval auto_mode_swe.py -T arm=$arm -T main=ml-team/opus -T n=60 -T epochs=2 \
    --max-samples ${MAX_SAMPLES:-6} --no-fail-on-error --log-dir logs/real-$arm --display none > logs/real-$arm.out 2>&1 &
done
wait
