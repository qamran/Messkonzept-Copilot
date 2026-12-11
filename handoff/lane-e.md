# Lane E: pre-eval for the final evals (MKC-365.1)

**Last updated:** 11.12.2026, 08:52

Only this lane's agents write this file; the coordinator keeps `internal/HANDOFF.md` (outside git). Times are local time (CET) from git and GitHub, never estimated. The lane's earlier tickets (MKC-40, MKC-333) are merged; their history is in git.

- **Tickets, in order:** `MKC-365.1` (#670, sub-issue of `MKC-365`, #365)
- **Branch and worktree:** `mkc-365-pre-eval`, cut from `main` `feabfa06`
- **Owns:** `eval/e6/candidates-confirm.yaml`, `evalJob.env` in `deploy/helm/mkc/` (`templates/eval-job.yaml`, `values.yaml`), its rules in `scripts/check_helm.py`, the runbook steps 4b, 4c and 5 of "Run an eval in production", new tests `backend/tests/eval/test_e6_candidates_confirm_365.py` and `backend/tests/test_check_helm_eval_env_365.py`
- **Decision numbers:** 325
- **Status doc:** never edited by a lane (decision 142)

## In progress

- `MKC-365.1` (#670): one agent writes the tests and the code (a small ticket), tests first. Red tests committed: 25 failed, 2 passed (the default render and a plain setting already pass).

## Next steps

1. Build `candidates-confirm.yaml`, `evalJob.env` with its guard, the `check_helm.py` rules, the runbook steps and decision 325; then gate, push and open the PR.

## Recent log

- **11.12.2026 08:52** Red tests for MKC-365.1: `pytest tests/test_check_helm_eval_env_365.py tests/eval/test_e6_candidates_confirm_365.py` with Helm 4.3.1 on PATH: 25 failed, 2 passed.
