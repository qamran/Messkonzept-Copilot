"""MKC-60: the monthly restore test's workflow and its place in `check_workflows.py`.

Rulings G1 to G5 of the wave 14 lane brief (06.12.2026):

- G1: its own workflow file, `.github/workflows/restore-test.yml`, run by a monthly `schedule`
  and by `workflow_dispatch`; never by a pull request or a push.
- G2: it reads one new secret, `MKC_BACKUP_READ_URL` (a read-and-list link for `nightly/`).
- G3: nothing leaves the runner (no artifact, no cache); the downloaded file is removed in a
  step with `if: always()`.
- G4: no write permission; a failed run fails the job.
- G5: `check_workflows.py` gets a narrow exception: the restore workflow may read only that
  one secret, in a job with an environment of its own; `ci.yml` and every other workflow
  stay secret-free (except `cd.yml`).

Pinned interfaces (the development agent may change them with a reason in the PR body):

- The file `.github/workflows/restore-test.yml`; the secret `MKC_BACKUP_READ_URL`, handed to
  the script only through an `env:` key (never inside `run:` text, never in argv).
- The job runs `scripts/restore_test.sh`.
- Every job of it carries `check_workflows.HOME_GUARD` in its `if:` (the Turing mirror runs
  Actions too and never has the secret, so a monthly run there would fail every month).
- The job that reads the secret has an `environment:` other than `production` (G5 names
  `restore-test` as an example; any own name passes these tests).
- `check_workflows.problems(root)` names `restore-test.yml` in every refusal of the restore
  workflow, and refuses the file's absence.

The variants mutate a copy of the head's restore workflow, so each test first asserts that
the head has the file; on the red head they fail on that line. The tests marked "guard" are
green today (any secret outside `cd.yml` is refused) and must stay green.
"""

import re
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows  # noqa: E402

WORKFLOWS = ROOT / ".github" / "workflows"
RESTORE = WORKFLOWS / "restore-test.yml"
RESTORE_NAME = "restore-test.yml"
SECRET = "MKC_BACKUP_READ_URL"
SECRET_REF = re.compile(r"\bsecrets\s*\.\s*([A-Za-z_][A-Za-z0-9_]*)")
SCRIPT = "scripts/restore_test.sh"
PINNED_CHECKOUT = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"


def _restore_text() -> str:
    assert RESTORE.is_file(), f"{RESTORE_NAME} missing: the monthly restore workflow (G1)"
    return RESTORE.read_text(encoding="utf-8")


def _restore_yaml() -> dict[Any, Any]:
    data = yaml.safe_load(_restore_text())
    assert isinstance(data, dict)
    return data


def _triggers(data: dict[Any, Any]) -> dict[str, Any]:
    # PyYAML (YAML 1.1) loads the key `on` as True.
    on = data.get("on", data.get(True))
    assert isinstance(on, dict), f"'on:' must be a mapping of events, got {on!r}"
    return on


def _jobs(data: dict[Any, Any]) -> dict[str, dict[str, Any]]:
    jobs = data.get("jobs")
    assert isinstance(jobs, dict) and jobs, "the restore workflow has no jobs"
    return jobs


def _bare(condition: object) -> str:
    """An `if:` value without its optional `${{ }}` wrapper."""
    text = str(condition or "").strip()
    if text.startswith("${{") and text.endswith("}}"):
        text = text[3:-2].strip()
    return text


def _copy_root(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    return tmp_path


def _with_restore(tmp_path: Path, text: str) -> Path:
    root = _copy_root(tmp_path)
    (root / ".github" / "workflows" / RESTORE_NAME).write_text(text, encoding="utf-8")
    return root


def _restore_problems(root: Path) -> list[str]:
    return [p for p in check_workflows.problems(root) if RESTORE_NAME in p]


# --- the head's workflow (G1 to G4) ---------------------------------------------------------


def test_the_restore_workflow_exists() -> None:
    assert RESTORE.is_file(), f"{RESTORE_NAME} missing: the monthly restore workflow (G1)"


def test_it_runs_only_on_a_schedule_and_by_hand() -> None:
    triggers = _triggers(_restore_yaml())
    assert set(triggers) == {"schedule", "workflow_dispatch"}, (
        f"the restore test runs only monthly and by hand, never on a PR or a push: {triggers}"
    )


def test_the_schedule_is_monthly() -> None:
    schedule = _triggers(_restore_yaml())["schedule"]
    assert isinstance(schedule, list) and len(schedule) == 1, schedule
    fields = str(schedule[0]["cron"]).split()
    assert len(fields) == 5, fields
    minute, hour, day, month, weekday = fields
    assert minute.isdigit() and hour.isdigit(), f"one fixed time of day: {fields}"
    assert day.isdigit() and 1 <= int(day) <= 28, f"one fixed day of the month (1-28): {fields}"
    assert month == "*" and weekday == "*", f"every month, any weekday: {fields}"


def test_top_level_permissions_are_read_only() -> None:
    data = _restore_yaml()
    assert data.get("permissions") == {"contents": "read"}, data.get("permissions")
    for name, job in _jobs(data).items():
        assert "write" not in str(job.get("permissions", "")), f"job '{name}' asks for write"


def test_every_job_runs_only_in_the_home_repo() -> None:
    for name, job in _jobs(_restore_yaml()).items():
        assert _bare(job.get("if")) == check_workflows.HOME_GUARD, (
            f"job '{name}' needs exactly 'if: {check_workflows.HOME_GUARD}' (the mirror has no "
            "secret; any other condition could skip the run silently, so nothing alerts)"
        )


def test_a_failed_restore_fails_the_job() -> None:
    """G4: the alert is the failed run; nothing may mask the script's failure."""
    assert "continue-on-error" not in _restore_text(), "continue-on-error hides a failed restore"
    steps = [
        step
        for job in _jobs(_restore_yaml()).values()
        for step in job.get("steps", [])
        if SCRIPT in str(step.get("run", ""))
    ]
    assert len(steps) == 1, f"exactly one step runs {SCRIPT}: {steps}"
    assert "if" not in steps[0], f"the restore step runs every time, no 'if:': {steps[0]}"
    after = str(steps[0]["run"]).split(SCRIPT, 1)[1]
    assert "||" not in after and "; true" not in after, f"the script's exit code is masked: {after}"


def test_it_reads_only_the_one_read_secret() -> None:
    names = set(SECRET_REF.findall(_restore_text()))
    assert names == {SECRET}, f"the restore workflow may read only {SECRET}: {sorted(names)}"
    assert "toJSON(secrets)" not in _restore_text() and "inherit" not in _restore_text()


def test_the_secret_reaches_the_script_only_through_env() -> None:
    for name, job in _jobs(_restore_yaml()).items():
        for step in job.get("steps", []):
            assert "secrets." not in str(step.get("run", "")), (
                f"job '{name}': a secret inside 'run:' text can reach argv or the log"
            )
            assert "secrets." not in str(step.get("with", "")), f"job '{name}': secret in with:"
    in_env = [
        value
        for job in _jobs(_restore_yaml()).values()
        for scope in [job, *job.get("steps", [])]
        for value in (scope.get("env") or {}).values()
        if SECRET in str(value)
    ]
    assert in_env, f"{SECRET} must be handed over in an 'env:' key"


def test_the_job_that_reads_the_secret_has_its_own_environment() -> None:
    for name, job in _jobs(_restore_yaml()).items():
        if "secrets." not in str(job):
            continue
        env = job.get("environment")
        env_name = env.get("name") if isinstance(env, dict) else env
        assert env_name and env_name != "production", (
            f"job '{name}' reads the read secret; it needs an environment of its own, not "
            f"production (G5): {env!r}"
        )


def test_it_runs_the_restore_script() -> None:
    runs = [
        str(step.get("run", ""))
        for job in _jobs(_restore_yaml()).values()
        for step in job.get("steps", [])
    ]
    assert any(SCRIPT in run for run in runs), f"no step runs {SCRIPT}"


def test_the_download_is_removed_in_an_always_step() -> None:
    for name, job in _jobs(_restore_yaml()).items():
        if not any(SCRIPT in str(s.get("run", "")) for s in job.get("steps", [])):
            continue
        last = job["steps"][-1]
        assert _bare(last.get("if")).replace(" ", "") == "always()", (
            f"job '{name}': the last step must remove the download with 'if: always()' (G3)"
        )
        assert re.search(r"\brm\b", str(last.get("run", ""))), (
            f"job '{name}': the 'if: always()' step must remove the downloaded file"
        )
        return
    pytest.fail(f"no job runs {SCRIPT}")


@pytest.mark.parametrize(
    "action", ["actions/upload-artifact", "actions/cache", "actions/upload-pages-artifact"]
)
def test_nothing_leaves_the_runner(action: str) -> None:
    assert action not in _restore_text(), f"{action}: no dump or artifact leaves the runner"


def test_the_head_passes_the_workflow_check() -> None:
    """Guard: green today, must stay green with the new workflow."""
    assert check_workflows.problems(ROOT) == []


# --- check_workflows.py's narrow exception (G5) ------------------------------------------


def test_the_check_passes_the_head_restore_workflow(tmp_path: Path) -> None:
    root = _with_restore(tmp_path, _restore_text())
    assert check_workflows.problems(root) == []


def test_the_check_refuses_a_missing_restore_workflow(tmp_path: Path) -> None:
    root = _copy_root(tmp_path)
    (root / ".github" / "workflows" / RESTORE_NAME).unlink(missing_ok=True)
    assert _restore_problems(root), (
        f"check_workflows.py must name a missing {RESTORE_NAME} (the restore test must exist)"
    )


def test_the_check_refuses_another_secret_in_the_restore_workflow(tmp_path: Path) -> None:
    text = _restore_text()
    assert f"secrets.{SECRET}" in text
    root = _with_restore(tmp_path, text.replace(f"secrets.{SECRET}", "secrets.MKC_OTHER"))
    assert _restore_problems(root), "a second secret in the restore workflow must be refused"


def test_the_check_refuses_the_upload_secret_in_the_restore_workflow(tmp_path: Path) -> None:
    text = _restore_text()
    assert f"secrets.{SECRET}" in text
    mutated = text.replace(f"secrets.{SECRET}", "secrets.MKC_BACKUP_UPLOAD_URL")
    assert _restore_problems(_with_restore(tmp_path, mutated))


@pytest.mark.parametrize(
    "spelling", ["${{ toJSON(secrets) }}", "${{ toJSON( secrets ) }}"], ids=["tojson", "spaced"]
)
def test_the_check_refuses_all_secrets_in_the_restore_workflow(
    tmp_path: Path, spelling: str
) -> None:
    text = _restore_text()
    assert f"${{{{ secrets.{SECRET} }}}}" in text, "the secret as '${{ secrets.NAME }}'"
    mutated = text.replace(f"${{{{ secrets.{SECRET} }}}}", spelling, 1)
    assert _restore_problems(_with_restore(tmp_path, mutated))


@pytest.mark.parametrize(
    "event",
    ["  push:\n    branches: [main]\n", "  pull_request:\n    branches: [main]\n", "  push:\n"],
    ids=["push", "pull_request", "bare-push"],
)
def test_the_check_refuses_a_pr_or_push_trigger(tmp_path: Path, event: str) -> None:
    text = _restore_text()
    line = re.search(r"^  workflow_dispatch:[ \t]*\n", text, re.MULTILINE)
    assert line, "the 'on:' block lists '  workflow_dispatch:' on its own line"
    mutated = text[: line.end()] + event + text[line.end() :]
    assert _restore_problems(_with_restore(tmp_path, mutated)), (
        f"a restore workflow triggered by {event.split(':')[0].strip()} must be refused"
    )


def test_the_check_refuses_the_secret_without_an_environment(tmp_path: Path) -> None:
    text = _restore_text()
    mutated, count = re.subn(r"^    environment:.*\n(?:      .*\n)*", "", text, flags=re.MULTILINE)
    assert count, "the job has a job-level 'environment:'"
    assert _restore_problems(_with_restore(tmp_path, mutated))


def test_the_check_refuses_the_production_environment(tmp_path: Path) -> None:
    text = _restore_text()
    mutated, count = re.subn(
        r"^    environment:.*\n(?:      .*\n)*",
        "    environment: production\n",
        text,
        flags=re.MULTILINE,
    )
    assert count
    assert _restore_problems(_with_restore(tmp_path, mutated)), (
        "the read secret runs in its own environment, not production's (G5)"
    )


def test_the_check_refuses_a_job_without_the_home_guard(tmp_path: Path) -> None:
    text = _restore_text()
    mutated, count = re.subn(
        r"^    if:.*qamran/Messkonzept-Copilot.*\n", "", text, flags=re.MULTILINE
    )
    assert count, "the job has a job-level home-repo 'if:'"
    assert _restore_problems(_with_restore(tmp_path, mutated))


# Any 40-hex pin: the pin check passes, so the refusal must come from the restore rule.
@pytest.mark.parametrize(
    "action",
    [
        "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",
        "actions/cache@5a3ec84eff668545956fd18022155c47e93e2684",
    ],
    ids=["upload-artifact", "cache"],
)
def test_the_check_refuses_an_artifact_or_cache(tmp_path: Path, action: str) -> None:
    text = _restore_text().rstrip("\n") + "\n"
    step = f"      - uses: {action}\n        with:\n          path: dump\n"
    assert _restore_problems(_with_restore(tmp_path, text + step)), (
        f"{action.split('@')[0]}: no dump leaves the runner (G3)"
    )


def test_the_check_refuses_continue_on_error(tmp_path: Path) -> None:
    text = _restore_text()
    guard = re.search(r"^    if:.*qamran/Messkonzept-Copilot.*\n", text, re.MULTILINE)
    assert guard, "the job has a job-level home-repo 'if:'"
    mutated = text[: guard.end()] + "    continue-on-error: true\n" + text[guard.end() :]
    assert _restore_problems(_with_restore(tmp_path, mutated)), (
        "a restore job that may fail silently never alerts (G4)"
    )


def test_the_check_refuses_a_write_permission(tmp_path: Path) -> None:
    text = _restore_text()
    mutated = text.replace("contents: read", "contents: write", 1)
    assert mutated != text
    assert _restore_problems(_with_restore(tmp_path, mutated))


def test_the_check_refuses_an_unpinned_action(tmp_path: Path) -> None:
    text = _restore_text()
    match = re.search(r"uses:\s*(actions/checkout@[0-9a-f]{40})", text)
    assert match, f"the restore workflow checks out the repo ({PINNED_CHECKOUT})"
    mutated = text.replace(match.group(1), "actions/checkout@v7")
    assert _restore_problems(_with_restore(tmp_path, mutated))


def test_the_read_secret_in_another_workflow_is_refused(tmp_path: Path) -> None:
    """The exception is by file name: a copy of the restore workflow under another name."""
    root = _with_restore(tmp_path, _restore_text())
    (root / ".github" / "workflows" / "restore-copy.yml").write_text(
        _restore_text(), encoding="utf-8"
    )
    assert any("restore-copy.yml" in p and "secret" in p for p in check_workflows.problems(root))


def test_the_read_secret_in_ci_is_refused(tmp_path: Path) -> None:
    """Guard: ci.yml stays secret-free."""
    root = _copy_root(tmp_path)
    ci = root / ".github" / "workflows" / "ci.yml"
    text = ci.read_text(encoding="utf-8")
    anchor = re.search(r"^      - run: uv run pytest -v\n", text, re.MULTILINE)
    assert anchor
    step = f"        env:\n          URL: ${{{{ secrets.{SECRET} }}}}\n"
    ci.write_text(text[: anchor.end()] + step + text[anchor.end() :], encoding="utf-8")
    assert any("ci.yml" in p and "secret" in p for p in check_workflows.problems(root))


def test_the_read_secret_in_a_new_workflow_is_refused(tmp_path: Path) -> None:
    """Guard: a third workflow with the read secret is refused."""
    root = _copy_root(tmp_path)
    (root / ".github" / "workflows" / "other.yml").write_text(
        "name: other\non:\n  workflow_dispatch:\npermissions:\n  contents: read\njobs:\n"
        "  x:\n    runs-on: ubuntu-24.04\n    environment: restore-test\n    steps:\n"
        f"      - run: echo hi\n        env:\n          URL: ${{{{ secrets.{SECRET} }}}}\n",
        encoding="utf-8",
    )
    assert any("other.yml" in p and "secret" in p for p in check_workflows.problems(root))
