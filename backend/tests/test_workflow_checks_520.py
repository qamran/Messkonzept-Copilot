"""MKC-520 (lane G, rulings G-2 and G-4), red tests: false passes the workflow checks miss.

Items 1, 2 and 4 of the issue (the review notes of PR #517 and PR #518):

- Item 1 (`restore_problems`): the step that runs `scripts/restore_test.sh` must run exactly
  that script (`run: bash scripts/restore_test.sh`), so nothing can mask its exit code or use
  the read link in a second command; and the cron must be able to fire (five fields, each in
  range, and a day that exists in the month).
- Item 2 (`restore_problems`): the secret only in the `env:` of the script's own step; never
  in the job-level `env:` and never in another step's `env:`.
- Item 4 (`eval_gate_problems`): the gate's `run:` line masks no exit code (`|| true`,
  `|| exit 0`, a pipe), the job has no `needs:` (a skipped dependency would skip the required
  check) and no `shell:` override (a shell without `-e` could pass a failed command).

Pinned interfaces (the development agent may change them with a reason in the PR body):

- A refusal of the restore workflow names `restore-test.yml`; a refusal of the gate job names
  `'eval-gate'` (as the MKC-60 and MKC-35 tests pin).
- The head's workflows stay unchanged and pass (`check_workflows.problems(ROOT) == []`).

Each variant first asserts that its anchor is in the head's text, then mutates a tmp copy of
`.github/`. On the red head the variants fail because the check finds no new problem.
"""

import re
import shutil
import sys
from pathlib import Path

import pytest

from tests.test_workflow_checks_eval_gate import JOB, _job, _new_problems, _with_job

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

RESTORE_NAME = "restore-test.yml"
RESTORE = ROOT / ".github" / "workflows" / RESTORE_NAME
SCRIPT_RUN = "        run: bash scripts/restore_test.sh\n"
SECRET_LINE = "          MKC_BACKUP_READ_URL: ${{ secrets.MKC_BACKUP_READ_URL }}\n"
JOB_ENV = "    env:\n      MKC_RESTORE_CONTAINER: mkc-restore-test\n"
CLEANUP_ENV = "        if: always()\n        env:\n"
CRON = re.compile(r'(- cron: ")([^"]*)(")')
GATE_RUN = '        run: uv run mkc eval gate --base origin/main --event "$GITHUB_EVENT_PATH"\n'
GATE_DEFAULTS = "    defaults:\n      run:\n        working-directory: backend\n"


def _restore_text() -> str:
    return RESTORE.read_text(encoding="utf-8")


def _restore_problems(tmp_path: Path, text: str) -> list[str]:
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    (tmp_path / ".github" / "workflows" / RESTORE_NAME).write_text(text, encoding="utf-8")
    return [p for p in check_workflows.problems(tmp_path) if RESTORE_NAME in p]


def _replace(text: str, old: str, new: str) -> str:
    assert old in text, f"the head's workflow no longer has {old!r}"
    return text.replace(old, new, 1)


# --- guards (green today, must stay green) -------------------------------------------------


def test_the_head_passes_every_workflow_check() -> None:
    assert check_workflows.problems(ROOT) == []


def test_the_head_restore_workflow_passes(tmp_path: Path) -> None:
    assert _restore_problems(tmp_path, _restore_text()) == []


@pytest.mark.parametrize("cron", ["0 4 1 * *", "30 23 28 * *", "0 0 15 1-12 *"])
def test_another_monthly_cron_that_fires_passes(tmp_path: Path, cron: str) -> None:
    text = _restore_text()
    assert CRON.search(text), "the head's workflow no longer has a quoted cron"
    assert _restore_problems(tmp_path, CRON.sub(rf"\g<1>{cron}\g<3>", text, count=1)) == []


def test_publish_needing_the_gate_is_not_refused(tmp_path: Path) -> None:
    text = _with_job()
    assert re.search(r"^    needs: \[[^\]]*\beval-gate\b", text, re.MULTILINE)
    assert _new_problems(tmp_path, text) == []


# --- item 1: the script step runs exactly the script ----------------------------------------

SCRIPT_VARIANTS = {
    "exit-0-after": "        run: |\n          bash scripts/restore_test.sh\n          exit 0\n",
    "true-after": "        run: |\n          bash scripts/restore_test.sh\n          true\n",
    "set-e-off": "        run: |\n          set +e\n          bash scripts/restore_test.sh\n"
    "          exit 0\n",
    "pipe-cat": "        run: bash scripts/restore_test.sh | cat\n",
    "pipe-tee": "        run: bash scripts/restore_test.sh | tee restore.log\n",
    "secret-after": "        run: |\n          bash scripts/restore_test.sh\n"
    '          curl -fsS "$MKC_BACKUP_READ_URL" > /dev/null\n',
    "secret-before": '        run: |\n          echo "$MKC_BACKUP_READ_URL" | wc -c\n'
    "          bash scripts/restore_test.sh\n",
    "secret-and": '        run: bash scripts/restore_test.sh && curl -fsS "$MKC_BACKUP_READ_URL"\n',
}


@pytest.mark.parametrize("name", sorted(SCRIPT_VARIANTS))
def test_a_script_step_that_runs_more_than_the_script_is_refused(tmp_path: Path, name: str) -> None:
    text = _replace(_restore_text(), SCRIPT_RUN, SCRIPT_VARIANTS[name])
    found = _restore_problems(tmp_path, text)
    assert found, f"{name}: the step must run exactly 'bash scripts/restore_test.sh'"


@pytest.mark.parametrize(
    "cron",
    [
        "0 0 31 2 *",  # 31 February
        "0 0 30 2 *",  # 30 February
        "0 0 31 4 *",  # 31 April
        "60 5 3 * *",  # minute out of range
        "17 24 3 * *",  # hour out of range
        "17 5 32 * *",  # day out of range
        "17 5 0 * *",  # day 0
        "17 5 3 13 *",  # month out of range
        "17 5 3 * *  *",  # six fields
        "17 5 3 *",  # four fields
    ],
)
def test_a_cron_that_never_fires_is_refused(tmp_path: Path, cron: str) -> None:
    text = _restore_text()
    assert CRON.search(text), "the head's workflow no longer has a quoted cron"
    found = _restore_problems(tmp_path, CRON.sub(rf"\g<1>{cron}\g<3>", text, count=1))
    assert any("cron" in p for p in found), f"{cron!r} never fires: {found}"


# --- item 2: the secret only in the script step's env ---------------------------------------


def test_the_secret_in_the_job_env_is_refused(tmp_path: Path) -> None:
    text = _replace(_restore_text(), SECRET_LINE, "")
    text = _replace(text, JOB_ENV, JOB_ENV + SECRET_LINE[4:])
    assert "secrets.MKC_BACKUP_READ_URL" in text
    found = _restore_problems(tmp_path, text)
    assert found, "the read link only in the script step's env, not the job's"


def test_the_secret_in_the_job_env_and_the_step_env_is_refused(tmp_path: Path) -> None:
    text = _replace(_restore_text(), JOB_ENV, JOB_ENV + SECRET_LINE[4:])
    found = _restore_problems(tmp_path, text)
    assert found, "the read link only in the script step's env, not the job's"


def test_the_secret_in_another_steps_env_is_refused(tmp_path: Path) -> None:
    text = _replace(_restore_text(), CLEANUP_ENV, CLEANUP_ENV + SECRET_LINE)
    found = _restore_problems(tmp_path, text)
    assert found, "only the step that runs the script may get the read link"


# --- item 4: the eval gate job ---------------------------------------------------------------


def _gate_variant(old: str, new: str) -> str:
    text = _with_job()
    job = _job(text)
    assert old in job, f"the head's '{JOB}' job no longer has {old!r}"
    return text.replace(job, job.replace(old, new, 1), 1)


GATE_VARIANTS = {
    "or-true": (GATE_RUN, GATE_RUN.rstrip("\n") + " || true\n"),
    "or-exit-0": (GATE_RUN, GATE_RUN.rstrip("\n") + " || exit 0\n"),
    "or-colon": (GATE_RUN, GATE_RUN.rstrip("\n") + " || :\n"),
    "pipe-tee": (GATE_RUN, GATE_RUN.rstrip("\n") + " | tee gate.log\n"),
    "needs-inline": (f"  {JOB}:\n", f"  {JOB}:\n    needs: [backend]\n"),
    "needs-scalar": (f"  {JOB}:\n", f"  {JOB}:\n    needs: backend\n"),
    "needs-block": (f"  {JOB}:\n", f"  {JOB}:\n    needs:\n      - backend\n"),
    "shell-step": (GATE_RUN, GATE_RUN + "        shell: bash {0}\n"),
    "shell-defaults": (GATE_DEFAULTS, GATE_DEFAULTS + "        shell: bash {0}\n"),
}


@pytest.mark.parametrize("name", sorted(GATE_VARIANTS))
def test_a_gate_job_that_can_pass_without_the_gate_is_refused(tmp_path: Path, name: str) -> None:
    if name.startswith("needs"):
        text = _with_job()
        old, new = GATE_VARIANTS[name]
        assert old in text
        text = text.replace(old, new, 1)
    else:
        text = _gate_variant(*GATE_VARIANTS[name])
    found = _new_problems(tmp_path, text)
    assert any(f"'{JOB}'" in p for p in found), f"{name}: {found}"
