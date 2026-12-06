#!/usr/bin/env bash
# The monthly restore test (MKC-60, decision 228; runbook "Restore test"). Run by
# .github/workflows/restore-test.yml from the repo root:
#
#   MKC_BACKUP_READ_URL=<read link> bash scripts/restore_test.sh
#
# 1. Downloads the latest nightly/mkc-<UTC time>.sql.gz with the read link
#    (scripts/fetch_latest_dump.py) into MKC_RESTORE_DIR.
# 2. Restores it into a throwaway Postgres (scripts/restore_backup.sh; MKC_RESTORE_CONTAINER
#    is passed on) and checks the row counts against scripts/restore_minimums.txt
#    (scripts/check_restore_counts.py).
# The repo is public, so the log gets only the object name and the checked counts: never
# the link, a row or psql's error text (its context quotes the row that failed). The
# download is removed on every exit. Exit 0 = restored and every count at its minimum.
set -euo pipefail

if [ -z "${MKC_BACKUP_READ_URL:-}" ]; then
  echo "MKC_BACKUP_READ_URL is not set: the restore test needs the read link" \
    "(runbook, 'Restore test'); failing so the missing link is noticed" >&2
  exit 1
fi

# The Windows Store stub answers to `python3` but does not run (as in scripts/pre_pr.sh).
if ! python3 -c 'import sys' >/dev/null 2>&1; then
  python3() { "${PYTHON:-python}" "$@"; }
fi

dir="${MKC_RESTORE_DIR:-${RUNNER_TEMP:-${TMPDIR:-/tmp}}/mkc-restore}"
mkdir -p "$dir"
log="$(mktemp)"
cleanup() {
  rm -f "$log"
  find "$dir" -type f -delete 2>/dev/null || true
}
trap cleanup EXIT

dump="$(python3 scripts/fetch_latest_dump.py "$dir")" || {
  echo "restore test failed: no dump downloaded" >&2
  exit 1
}

# restore_backup.sh's stdout is "table|count" lines; its stderr (progress and psql's
# errors) goes to a file outside the download folder and is never printed as it is.
if ! counts="$(bash scripts/restore_backup.sh "$dump" 2>"$log")"; then
  # Shown: that psql failed and where (the table and the dump's line in its COPY block), and
  # restore_backup.sh's own notes. Never psql's message or context: they quote the row.
  sed -n \
    -e 's/^\(psql:[^:]*:[0-9]*: \)\{0,1\}\(ERROR\|FATAL\):.*/psql \2 (message hidden: it can quote a row)/p' \
    -e 's/^CONTEXT:  COPY \([a-z_][a-z0-9_]*\), line \([0-9]*\)[,:].*/psql stopped in COPY \1, line \2/p' \
    -e '/^Postgres did not start$/p' \
    -e '/^a container named [A-Za-z0-9_.-]* already exists; /p' \
    "$log" | head -n 5 >&2
  echo "restore test failed: the dump did not restore" >&2
  exit 1
fi
sed -n 's/^restored \([0-9]* bytes in [0-9]* s\)$/restored \1/p' "$log" >&2

if ! printf '%s\n' "$counts" | python3 scripts/check_restore_counts.py scripts/restore_minimums.txt; then
  echo "restore test failed: the row counts are below the minimums" >&2
  exit 1
fi
echo "restore test passed"
