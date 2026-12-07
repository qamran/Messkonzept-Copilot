"""Check that scripts/pre_pr.sh runs CI's `backend`, `backend-full` and `docs` commands (MKC-168.1).

Every command line of every `run:` step in the `backend`, `backend-full` and `docs` jobs of
.github/workflows/ci.yml must appear, as a whole line, in scripts/pre_pr.sh. Only the
environment may differ from CI (database port, the python3 shim), never the commands.

MKC-570 (decision 279): the `backend` steps that run the selected tests (they name
`select_tests`) are CI's own shell around the selector and are not copied line by line;
instead the gate must run the selector (`select_tests.py`) and keep the `PRE_PR_FULL`
switch to the full suite, whose commands (`uv run pytest -v` and tier B) come from
`backend-full`.

Usage: python scripts/check_pre_pr.py  (exit code 0 = ok, 1 = problems)
"""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
JOBS = ("backend", "backend-full", "docs")
SELECTOR = "select_tests"


def job_block(workflow: str, job: str) -> str:
    """The text of one job under `jobs:` (two-space indent), up to the next job."""
    match = re.search(rf"^  {re.escape(job)}:\n(.*?)(?=^  [\w-]+:\n|\Z)", workflow, re.M | re.S)
    return match.group(1) if match else ""


def run_steps(block: str) -> list[list[str]]:
    """The command lines of each `run:` step of a job, without comments and blank lines."""
    steps: list[list[str]] = []
    lines = block.splitlines()
    i = 0
    while i < len(lines):
        match = re.match(r"^(\s*)(?:- )?run: ?(.*)$", lines[i])
        i += 1
        if not match:
            continue
        indent, rest = len(match.group(1)), match.group(2).strip()
        if not rest:  # `defaults: run:` is a mapping, not a step
            continue
        if rest not in ("|", ">", "|-", ">-"):
            steps.append([rest])
            continue
        commands: list[str] = []
        while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > indent):
            line = lines[i].strip()
            i += 1
            if line and not line.startswith("#"):
                commands.append(line)
        steps.append(commands)
    return steps


def run_commands(block: str) -> list[str]:
    """Each command line of the `run:` steps of a job, without comments and blank lines."""
    return [command for step in run_steps(block) for command in step]


def problems(root: Path = ROOT) -> list[str]:
    workflow_path = root / ".github" / "workflows" / "ci.yml"
    gate_path = root / "scripts" / "pre_pr.sh"
    if not workflow_path.is_file():
        return ["ci.yml: file missing"]
    if not gate_path.is_file():
        return ["scripts/pre_pr.sh: file missing"]
    workflow = workflow_path.read_text(encoding="utf-8")
    gate = gate_path.read_text(encoding="utf-8")
    gate_lines = {line.strip() for line in gate.splitlines()}
    found: list[str] = []
    for job in JOBS:
        steps = run_steps(job_block(workflow, job))
        if not steps:
            found.append(f"ci.yml: job '{job}' has no run commands (parser out of date?)")
        # MKC-570: the selected-tests steps are CI's shell around the selector
        commands = [c for step in steps if not any(SELECTOR in c for c in step) for c in step]
        found += [f"pre_pr.sh: missing CI {job} command: {c}" for c in commands if c not in gate_lines]
    if "select_tests.py" not in gate:
        found.append("pre_pr.sh: does not run the test selector (scripts/select_tests.py), as CI's "
                     "backend job does on a PR")
    if "PRE_PR_FULL" not in gate:
        found.append("pre_pr.sh: has no PRE_PR_FULL switch (PRE_PR_FULL=1 runs the full suite)")
    return found


if __name__ == "__main__":
    found = problems()
    for p in found:
        print(p)
    sys.exit(1 if found else 0)
