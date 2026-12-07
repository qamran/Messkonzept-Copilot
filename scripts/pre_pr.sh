#!/usr/bin/env bash
# MKC-168.1: the pre-PR gate. Runs exactly CI's `backend` and `docs` commands
# (.github/workflows/ci.yml; scripts/check_pre_pr.py keeps the two in step), then checks
# the branch's commits (scripts/commit_report.py). A PR is opened only when this exits 0;
# paste its output into the PR body as it is.
#
# MKC-570 (decision 279): pytest runs only the tests scripts/select_tests.py selects against
# BASE (as CI's `backend` job on a PR); the selector's summary line (the count and why) is in
# the output. PRE_PR_FULL=1 forces the full suite (CI's `backend-full`).
#
# Only the environment may differ from CI, never the commands:
# - the database: DATABASE_URL as set locally (Compose db on 127.0.0.1:5433), CI uses 5432
# - python3: where `python3` does not run (the Windows Store stub), $PYTHON or `python` runs
#
# Usage: bash scripts/pre_pr.sh [BASE]   (BASE for the commit check, default origin/main)
# Set PRE_PR_SKIP_COMMITS=1 to skip the commit check (the gate's own tests only).
#
# MKC-309.1 (decision 114): every step's output also goes to the gate log (PRE_PR_LOG,
# default .cache/pre_pr/gate.log, gitignored); the step "docs: PR body and restart file",
# scripts/pr_docs_report.py, writes the run's summary (head, pytest counts) next to it and
# checks the PR body (from PR_BODY, a draft file; an open PR's body is checked after its
# edit with --pr N) and the restart file against the head. MKC-305: the last step runs the
# report once more exactly as CI's `docs` job does (no body, base origin/main).
#
# MKC-396 (decision 142): a fully passing gate keeps a green marker (green.json next to the
# gate log: the head and its pytest line), only when its tree held no uncommitted code. When
# every file changed since that head (commits without rename detection, working tree and
# untracked files) is a `.md` file outside `backend/` (its prompts ship in the image), the
# backend steps are skipped and the marker's pytest line is carried forward, marked with its
# head; the docs steps, the commit check and the report still run. A failed full gate
# removes the marker; a failed docs-only gate keeps it. CI runs the `backend` job on every
# push regardless. Set PRE_PR_FULL=1 to force the full gate (and the full suite).
set -uo pipefail

ROOT="$(git rev-parse --show-toplevel)"
BASE="${1:-origin/main}"
LOG="${PRE_PR_LOG:-$ROOT/.cache/pre_pr/gate.log}"
mkdir -p "$(dirname "$LOG")"
: > "$LOG"
GREEN="$(dirname "$LOG")/green.json"
SELECTED="$(dirname "$LOG")/selected.txt"  # MKC-570: ALL, the selected test paths, or empty
rm -f "$SELECTED" "$SELECTED.err"
failed=()

# MKC-396: the head of the last fully passing gate, when only Markdown changed since then.
docs_only_since() {
  local head changed tree
  [ "${PRE_PR_FULL:-0}" = "1" ] && return 1
  [ -f "$GREEN" ] || return 1
  head="$(sed -n 's/.*"head": *"\([0-9a-f]\{40\}\)".*/\1/p' "$GREEN")"
  [ -n "$head" ] || return 1
  git -C "$ROOT" merge-base --is-ancestor "$head" HEAD 2>/dev/null || return 1
  # The commits since the marker (round 2 F1: the tree alone can hide a committed change),
  # then the working tree and untracked files; a failing git call never reads as "no code".
  changed="$(git -C "$ROOT" diff --name-only --no-renames "$head" HEAD)" || return 1
  tree="$(tree_changes)" || return 1
  if printf '%s\n%s\n' "$changed" "$tree" | code_paths >/dev/null; then
    return 1
  fi
  echo "$head"
}
# The paths a docs-only gate can't skip: not `.md`, or under backend/ (review round 1, N1).
code_paths() {
  awk 'NF && (!/\.md$/ || /^backend\//) { found = 1; print } END { exit !found }'
}
# The files the working tree changed against HEAD, then the untracked ones.
tree_changes() {
  git -C "$ROOT" diff --name-only --no-renames HEAD || return 1
  git -C "$ROOT" ls-files --others --exclude-standard || return 1
}
# Uncommitted or untracked code: a pytest line from this tree is not the head's (F1 (b)).
# A failing git call counts as dirty, so no marker is written (round 2 N9).
dirty_code() {
  local tree
  tree="$(tree_changes)" || return 0
  printf '%s\n' "$tree" | code_paths >/dev/null
}
green_line() {
  sed -n 's/.*"pytest": *"\(.*\)"}.*/\1/p' "$GREEN"
}
# MKC-570: the selector's line of that gate, when it ran only the selected tests.
green_select() {
  sed -n 's/.*"select": *"\([^"]*\)".*/\1/p' "$GREEN"
}

if ! python3 -c 'import sys' >/dev/null 2>&1; then
  python3() { "${PYTHON:-python}" "$@"; }
fi

step() {
  # step <name> <function>: run in a subshell, record a failure, carry on.
  # Not inside `if`: bash ignores `set -e` in an if condition, even in a subshell.
  local name="$1" rc
  { echo "== $name"; ("$2") 2>&1; } | tee -a "$LOG"
  rc=${PIPESTATUS[0]}
  if [ "$rc" -eq 0 ]; then
    echo "-- ok: $name" | tee -a "$LOG"
  else
    echo "-- FAILED: $name" | tee -a "$LOG"
    failed+=("$name")
  fi
}

# ---- CI job `backend` (working-directory: backend) ----
backend_sync() {
  cd "$ROOT/backend" || return 1
  uv sync --locked
}
backend_ruff() {
  cd "$ROOT/backend" || return 1
  uv run ruff check .
}
backend_format() {
  cd "$ROOT/backend" || return 1
  uv run ruff format --check .
}
backend_mypy() {
  cd "$ROOT/backend" || return 1
  uv run mypy
}
# MKC-570 (decision 279): the tests scripts/select_tests.py selects against BASE, as CI's
# `backend` job runs them on a PR. The full suite (CI's `backend-full`) when the selector
# says ALL, fails or prints no summary line (a broken or stubbed selector never reads as
# "no tests"), or with PRE_PR_FULL=1; none when it selects 0. Its summary line goes into
# the log: pr_docs_report.py reads it as the mark of a selected run.
backend_select() {
  local out summary
  cd "$ROOT" || return 1
  if [ "${PRE_PR_FULL:-0}" = "1" ]; then
    echo ALL > "$SELECTED"
    echo "pytest: the full suite (PRE_PR_FULL=1)"
    return 0
  fi
  out="$(python3 scripts/select_tests.py --base "$BASE" 2> "$SELECTED.err" | tr -d '\r')" || out=ALL
  tr -d '\r' < "$SELECTED.err"
  summary="$(tr -d '\r' < "$SELECTED.err" | grep '^select_tests: ' | tail -n 1)"
  case "$summary" in
    "select_tests: selected 0 test modules"*) : > "$SELECTED" ;;
    "select_tests: selected "*)
      if [ -n "$out" ] && [ "$out" != ALL ]; then
        printf '%s\n' "$out" > "$SELECTED"
      else
        echo ALL > "$SELECTED"
      fi ;;
    "select_tests: full suite"*) echo ALL > "$SELECTED" ;;
    *)
      echo ALL > "$SELECTED"
      echo "pytest: the full suite (the selector printed no summary line)" ;;
  esac
}
backend_pytest() {
  cd "$ROOT/backend" || return 1
  if [ ! -f "$SELECTED" ] || grep -qx ALL "$SELECTED"; then
    uv run pytest -v
  elif [ -s "$SELECTED" ]; then
    # pytest's exit 5: every selected test deselected by a marker (live, docker)
    uv run pytest -v $(cat "$SELECTED") || [ $? -eq 5 ]
  else
    echo "no backend tests selected"
  fi
}
# MKC-55 (ruling A-55-8): CI's tier B step, the LangGraph arm's tests with the extra's pin.
# MKC-570 (G-570-8): with selected tests, only when the selector says so.
backend_pytest_langgraph() {
  cd "$ROOT/backend" || return 1
  if [ -f "$SELECTED" ] && ! grep -qx ALL "$SELECTED" \
    && [ "$(cd "$ROOT" && python3 scripts/select_tests.py --base "$BASE" --tier-b 2>/dev/null | tr -d '\r')" = no ]; then
    echo "tier B not selected"
    return 0
  fi
  MKC_TEST_LANGGRAPH=1 uv run --with langgraph==1.2.25 pytest tests/eval/test_e4_langgraph_arm.py tests/eval/test_e4_langgraph_e4.py tests/eval/test_e4_langgraph_mutation_gaps.py -q
}

# ---- CI job `docs` (repo root) ----
docs_markdownlint() {
  cd "$ROOT" || return 1
  git ls-files -z '*.md' | xargs -0 npx --yes markdownlint-cli2@0.18.1
}
docs_check_scripts() {
  cd "$ROOT" || return 1
  fail=0
  for script in scripts/check_*.py; do
    echo "== $script"
    python3 "$script" || fail=1
  done
  exit "$fail"
}
docs_deploy_tests() {
  cd "$ROOT" || return 1
  set -e  # as CI's `bash -e` step shell: the first failure ends the step
  bash scripts/test_mkc_deploy.sh
  bash scripts/test_cd_deploy.sh
}

commits() {
  cd "$ROOT" || return 1
  python3 scripts/commit_report.py "$BASE"
}

pr_docs() {
  cd "$ROOT" || return 1
  python3 scripts/pr_docs_report.py --base "$BASE" --gate-log "$LOG" ${PR_BODY:+--body "$PR_BODY"}
}
# MKC-305: CI's `docs` report step as CI runs it (no body, base origin/main).
docs_report_ci() {
  cd "$ROOT" || return 1
  python3 scripts/pr_docs_report.py --base origin/main
}

GREEN_HEAD="$(docs_only_since)"
if [ -n "$GREEN_HEAD" ]; then
  {
    echo "== backend: skipped, docs only since the green gate at ${GREEN_HEAD:0:7}"
    green_select
    echo "pytest carried forward from the green gate at $GREEN_HEAD"
    green_line
  } | tee -a "$LOG"
else
  step "backend: uv sync --locked" backend_sync
  step "backend: ruff check" backend_ruff
  step "backend: ruff format --check" backend_format
  step "backend: mypy" backend_mypy
  step "backend: select tests" backend_select
  step "backend: pytest" backend_pytest
  step "backend: pytest, LangGraph arm (tier B)" backend_pytest_langgraph
fi
step "docs: markdownlint" docs_markdownlint
step "docs: check scripts" docs_check_scripts
step "docs: deploy script tests" docs_deploy_tests
if [ "${PRE_PR_SKIP_COMMITS:-0}" != "1" ]; then
  step "commits: subject, Refs trailer, size" commits
fi
step "docs: PR body and restart file" pr_docs
step "docs: PR docs report, as CI runs it" docs_report_ci

echo
if [ "${#failed[@]}" -eq 0 ]; then
  if [ -z "$GREEN_HEAD" ] && ! dirty_code; then
    # MKC-396: a full gate passed on the head's own tree; keep its head and pytest line.
    # A pytest summary line holds no `"` or `\`, so it goes into the JSON as it is.
    line="$(grep -E '^=+ [0-9]+ (passed|failed|error)' "$LOG" | tail -n 1 | tr -d '\r')"
    # MKC-570: a selected run keeps the selector's line too (it holds no `"` or `\`).
    mark="$(grep '^select_tests: selected ' "$LOG" | tail -n 1 | tr -d '\r')"
    if [ -n "$line" ] && [ -n "$mark" ]; then
      printf '{"head": "%s", "select": "%s", "pytest": "%s"}\n' \
        "$(git -C "$ROOT" rev-parse HEAD)" "$mark" "$line" > "$GREEN"
    elif [ -n "$line" ]; then
      printf '{"head": "%s", "pytest": "%s"}\n' "$(git -C "$ROOT" rev-parse HEAD)" "$line" > "$GREEN"
    fi
  fi
  echo "pre-PR gate: all steps passed"
  exit 0
fi
if [ -z "$GREEN_HEAD" ]; then
  rm -f "$GREEN"  # a failed full gate leaves no marker; a failed docs-only gate keeps it
fi
echo "pre-PR gate FAILED: ${failed[*]}"
exit 1
