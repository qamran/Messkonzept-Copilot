# Lane E: pre-eval for the final evals (MKC-365.1)

**Last updated:** 11.12.2026, 09:15

Only this lane's agents write this file; the coordinator keeps `internal/HANDOFF.md` (outside git). Times are local time (CET) from git and GitHub, never estimated. The lane's earlier tickets (MKC-40, MKC-333) are merged; their history is in git.

- **Tickets, in order:** `MKC-365.1` (#670, sub-issue of `MKC-365`, #365)
- **Branch and worktree:** `mkc-365-pre-eval`, cut from `main` `feabfa06`
- **Owns:** `eval/e6/candidates-confirm.yaml`, `evalJob.env` in `deploy/helm/mkc/` (`templates/eval-job.yaml`, `values.yaml`), its rules in `scripts/check_helm.py`, the runbook steps 4b, 4c and 5 of "Run an eval in production", new tests `backend/tests/eval/test_e6_candidates_confirm_365.py` and `backend/tests/test_check_helm_eval_env_365.py`
- **Decision numbers:** 325 (used)
- **Status doc:** never edited by a lane (decision 142)

## In progress

- `MKC-365.1` (#670): built; one agent wrote the tests and the code (a small ticket), tests first. Next: the PR, then `Testing`.
- Built: `candidates-confirm.yaml` (Luna for `extract_vision`, Sol for `infer_lbs`, as `models.yaml`); `evalJob.env` with the template's guard (decision 325); `check_helm.py` checks the guard, the empty default and refused plain values in a rendered Job; runbook step 4b note, step 4c, the `evalJob.env` example in step 5.
- For the coordinator's status-doc section: decision 325; no migration, no dependency, no live call, EUR 0. 4c: production's `advisor_rule` rows a person touched (`human_verified` or sent to review) can't be made by `mkc advisor rules sync`, so 4c copies them when production has any, before the sync.
- Open: CI's `backend` job has no Helm, so the 12 Helm tests of `test_check_helm_eval_env_365.py` skip there; they ran here with Helm 4.3.1. CI's `kind` job renders the default eval Job only; a negative `evalJob.env` render there needs a `ci.yml` change (a shared file, the full suite).

## Next steps

1. Push, open the PR, set #670 to `Testing`; the coordinator starts the review.

## Recent log

- **11.12.2026 09:15** After a PC crash, a new agent checked the tree (clean, `git fsck --connectivity-only` no error for the three commits). Checks on `4b7611ad`: the new tests 27 passed with Helm 4.3.1; covering tests 115 passed, 5 skipped (the image tests); `ruff check .` "All checks passed!", `ruff format --check .` "915 files already formatted", `mypy` "Success: no issues found in 152 source files"; 18 `scripts/check_*.py` exit 0; markdownlint 0 errors; `pr_docs_report.py --base origin/main` exit 0. `main` moved to `986aeb21` (PR #660); the branch merges into it without conflicts. The selector picks 123 test modules, so no `pre_pr.sh` (decision 303).
- **11.12.2026 08:57** Docs: runbook 4b note, 4c and the step 5 example, decision 325, the backlog line. Covering tests with Helm on PATH: 100 passed, 5 skipped (the image tests). All `scripts/check_*.py` exit 0; markdownlint 0 errors.
- **11.12.2026 08:54** Code (`d5776fa4`): the new tests 27 passed with Helm, 13 passed and 14 skipped without it. The default eval Job renders byte for byte as on `main` `feabfa06`.
- **11.12.2026 08:50** Red tests (`b575e8ff`) with Helm 4.3.1 on PATH: 25 failed, 2 passed.
