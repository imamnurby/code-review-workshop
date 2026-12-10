#!/usr/bin/env bash
# Attempt both preparation stages before reviewing the change.
set -u
cd "$(dirname "$0")/../../../.." || exit 2
if [ "$#" -gt 1 ]; then
    printf 'Usage: %s [BASE]\n' "$0" >&2
    exit 2
fi
baseline_ref=${1:-workshop/baseline}
if ! base=$(git rev-parse --verify --end-of-options "$baseline_ref^{commit}" 2>/dev/null); then
    printf 'Cannot find baseline commit or ref: %s\n' "$baseline_ref" >&2
    if [ "$baseline_ref" = workshop/baseline ]; then
        printf 'Run git fetch origin tag workshop/baseline, then try again.\n' >&2
    fi
    exit 2
fi
head=$(git rev-parse --verify HEAD) || exit 2
if ! git diff --quiet HEAD -- waitlist tests; then
    printf 'Use a committed waitlist and test tree for this demo.\n' >&2
    exit 2
fi
out=.review-demo/preparation.txt
mkdir -p .review-demo || exit 2
report=$(mktemp .review-demo/preparation.XXXXXX) || exit 2
trap 'rm -f "$report"' EXIT
{
    printf 'Base: %s\nHEAD: %s\n\n' "$base" "$head"
    printf 'Programmatic context\n'
    python .agents/skills/custom-review/scripts/collect-context.py "$base"
    context_status=$?
    printf '\nContext exit: %s\n\nRequired checks\n' "$context_status"
    bash .agents/skills/custom-review/scripts/run-checks.sh
    checks_status=$?
    printf '\nChecks exit: %s\n' "$checks_status"
} >"$report" 2>&1
mv "$report" "$out" || exit 2
cat "$out" || exit 2
printf '\nSaved raw context and diagnostics to %s\n' "$out"
if [ "$context_status" -ne 0 ] || [ "$checks_status" -ge 2 ]; then exit 2; fi
exit "$checks_status"
