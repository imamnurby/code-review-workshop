#!/usr/bin/env bash
# Run all required checks and retain each command's exit status.
set -u
cd "$(dirname "$0")/../../../.." || exit 2
result=0
run_check() {
    local module="$1" status
    shift
    printf '\n$ python -m %s' "$module"
    printf ' %s' "$@"
    printf '\n'
    if ! python -c 'import sys; from importlib.util import find_spec; sys.exit(find_spec(sys.argv[1]) is None)' "$module"; then
        printf '[not run] %s unavailable in the active Python environment\n' "$module"
        result=2
        return
    fi
    python -m "$module" "$@"
    status=$?
    case "$status" in
        0) printf '[exit 0] passed\n' ;;
        1)
            printf '[exit 1] reported diagnostics or failures; inspect output\n'
            if [ "$result" -lt 1 ]; then result=1; fi
            ;;
        *)
            printf '[exit %s] execution failed; inspect output\n' "$status"
            result=2
            ;;
    esac
}
run_check ruff check --no-cache waitlist tests
run_check isort --check-only waitlist tests
run_check pytest -q -p no:cacheprovider
exit "$result"
