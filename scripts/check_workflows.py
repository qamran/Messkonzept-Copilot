"""Check the GitHub Actions workflows against the CI safety rules (MKC-6.4, AGENTS.md safety rules).

- `.github/workflows/ci.yml` exists and has the jobs backend, backend-full, frontend,
  gitleaks, dependency-scan, docs, image, kind and eval-gate.
- MKC-570 (decisions 279, 280): the `backend` job runs the selected tests
  (`scripts/select_tests.py`), not the whole suite as a step (`- run: uv run pytest -v`),
  and checks out with `fetch-depth: 0` (the selector diffs against origin/main).
  `backend-full` runs the whole suite: its job-level `if:` is exactly BACKEND_FULL_IF (bare
  or in `${{ }}`: MKC-647, only `workflow_dispatch`, started by hand), one step runs exactly
  `uv run pytest -v`, one step runs tier B (`MKC_TEST_LANGGRAPH=1`), no selector, no step
  `if:` and no `continue-on-error`. The `pull_request` trigger lists the types `opened`,
  `synchronize` and `reopened`. `publish` needs every required job but `backend-full`
  (MKC-647: on `main` the `backend` job runs the tests selected against `HEAD^1`).
- No workflow uses `pull_request_target` or secrets (`secrets.x`, `secrets['x']`,
  `secrets: inherit`), so fork PRs get no secrets; only `cd.yml` (in the production
  environment) and `restore-test.yml` (one secret, MKC-60, below) may.
- Every workflow sets top-level `permissions: contents: read` and grants no write
  permission anywhere (`write`, `write-all`), also not per job. One exception (MKC-8.4):
  the job `publish` in `ci.yml` may have `packages: write`, and only with the exact
  job-level guard PUBLISH_GUARD (a push to main in the home repo).
- Every action is pinned to a full commit SHA (docker images to a digest).
- The dependency-scan job audits the frontend packages with `npm audit` (MKC-7.2).
- The image job (MKC-8.3) runs the Compose smoke test, scans the image with Grype
  (`--fail-on high`) and builds `linux/amd64,linux/arm64`.
- The kind job (MKC-9.4) lints the chart, checks its tool downloads and runs
  `scripts/kind_smoke.sh`; `publish` needs every required job.
- No `paths:` / `paths-ignore:` filters: a required check that never runs would block PRs.
- The gitleaks job (MKC-360, decision 133) scans only the history reachable from the
  checked-out HEAD (`gitleaks git .` with `--log-opts HEAD`, no event-specific range, no
  `if:`, `fetch-depth: 0`). Before the scan come two self-tests: a fake key in a directory
  is caught (`gitleaks dir`), and in a throwaway git repo under `/tmp/` a key on a side
  branch passes a scan with the same range (exit 0) while a scan without it fails (exit 1).
  The self-test's `git init` command itself names a path under `/tmp/` (MKC-391: a path
  after `&&`, `;`, `||` or `|` does not count). MKC-439: the command's operands are read
  (options and their values, such as `-b main` or `--template /tmp/t`, and redirects such as
  `> /dev/null` are skipped): exactly one target under `/tmp/` that is not the gitleaks
  binary's own path, and a `--separate-git-dir` only under `/tmp/`. No `gitleaks git` line,
  in any spelling (`gitleaks  git`, a flag before `git`), repeats `--log-opts`
  (gitleaks keeps the last one, so an earlier `HEAD` would hide a later `--all`).
- CD (MKC-10.4): `.github/workflows/cd.yml` runs only on a push to `main` (no other event),
  every job has the home-repo guard (the Turing mirror runs Actions too), every job that
  reads a secret runs in the `production` environment, the concurrency group never cancels
  a deploy, `backend` runs `scripts/cd_deploy.sh`, and `frontend` needs `backend` and deploys
  the prebuilt site. Secrets are allowed in `cd.yml` (and the restore test's one); never
  `secrets: inherit` or `toJSON(secrets)`. `ci.yml` runs the deploy script tests.
- The frontend job's `Vercel CLI` install step (MKC-310, decision 134) retries inside the
  step: exactly two attempts (a `for x in 1 2;` loop, or two installs), each
  `timeout -k <grace> <n> npm install --global --ignore-scripts vercel@<pinned>` with one
  limit of 1 to 10 minutes, `exit 1` after the last attempt, no `|| true` or
  `continue-on-error`, and a step `timeout-minutes` above both attempts and below the job's.
  MKC-391: `-k` with a grace above 0 is required (an `npm` that ignores SIGTERM is killed
  after the grace, which counts towards the attempt; `-k 0` turns the kill off), and each
  install is the condition of an `if ...; then` (under `bash -e` a bare failed install
  ends the step, so nothing retries), never a negated one (`if ! ...`). MKC-439: no pipe
  after an install (`| cat`, `2>&1 | tee ...`, `|& cat`): the step runs without `pipefail`,
  so the `if` would read the pipe's last command. Every pipe is refused, also behind a
  `set -o pipefail` (one simple rule).
- MKC-494: every backend `docker/build-push-action` step in `ci.yml` (`context: backend`)
  that reads a cache (`cache-from`) sets `no-cache-filters` with `runtime` among its stages,
  so the runtime stage, with its `apt-get upgrade -y` (MKC-492), is built fresh as the
  scanned image is, while the builder stage keeps the cache. A commented-out line or a
  `no-cache-filters` text in another step does not count.
- MKC-35 (decision 221): the `eval-gate` job is required and always runs (no job-level
  `if:`, no `if:` on any of its steps (ruling H16), no `continue-on-error`), so it can be a
  required check. It runs `mkc eval gate`
  with the event file (`GITHUB_EVENT_PATH`) and `fetch-depth: 0`, never `--live` (the live
  path stays off until MKC-365). No line of `ci.yml` reads
  `github.event.pull_request.body` (untrusted text; the gate reads the event file).
  MKC-520 (decision 250): the job has no `needs:` (a failed job it needs would skip the gate,
  and a skipped job passes a required check) and no `shell:` override (on a step, in the
  job's `defaults` or in the workflow's top-level `defaults`, ruling G-6); exactly one step
  runs exactly GATE_COMMAND, on its `run:` line or alone in a `run: |` block (ruling G-13: no
  `|| true`, pipe, `set +e`, `if`, `!`, `&` or second command). Fail-closed reading (G-14):
  a step with two spaces after its dash, a flow-style step or steps at the `steps:` key's
  own indent are refused in the job, since the step reader can't read them; and anywhere in
  `ci.yml` (G-17) a quoted mapping key (also after `{` or `,`), a `? ` complex key and any
  anchor or alias are refused, since a top-level `defaults` or an alias can reach the job.
  MKC-548 (decisions 270, 271): G-17 reads the YAML structure (`_YamlReader`, standard
  library only), so the text of a scalar (a `run: |` script, a plain `run: ls *tmp`, a
  quoted value) is never read as keys; a tag on any node outside a scalar is refused too
  (fail closed: how GitHub reads a tagged key is not tested).
- MKC-60 (decision 229): `.github/workflows/restore-test.yml`, the monthly restore test,
  exists and is the one other workflow that may read a secret, and only
  `MKC_BACKUP_READ_URL`, written `${{ secrets.MKC_BACKUP_READ_URL }}` as the value of a key
  in the `env:` of the step that runs `scripts/restore_test.sh` (never in `run:`, `with:`,
  the job's or the top-level `env:`, or another step, MKC-520), in a job with
  `environment: restore-test`. It runs
  only on `schedule` (one cron line) and `workflow_dispatch`; every job's `if:` is exactly
  the home-repo guard (any other condition could skip the run, and nothing would alert); no
  `continue-on-error`; no artifact, cache or pages upload (nothing leaves the runner); one
  step runs `scripts/restore_test.sh`, and that job's last step removes the download with
  `if: always()`. The general rules (read-only permissions, pinned actions) apply too.
  MKC-520 (decision 249): that step's `run:` is exactly `bash scripts/restore_test.sh`, with
  no continuation line (no `exit 0`, `| cat` or a second command using the read link); no
  `shell:` override anywhere in the file, no step layout the reader can't read (G-14), and
  no quoted mapping key, `? ` complex key, anchor, alias or tag outside a scalar's text
  anywhere in the file (G-17, read from the YAML structure since MKC-548); the
  cron fires every month (rulings G-8, G-9): one number each for the
  minute (0-59), the hour (0-23) and the day of the month (1-28), the month `*` or `1-12`,
  the weekday `*`, with no continuation line (G-15).

Usage: python scripts/check_workflows.py  (exit code 0 = ok, 1 = problems)
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = Path(".github/workflows")
CI = WORKFLOWS / "ci.yml"
CD = WORKFLOWS / "cd.yml"
CD_TRIGGER = "on:\n  push:\n    branches: [main]\n"
HOME_GUARD = "github.repository == 'qamran/Messkonzept-Copilot'"
DEPLOY_TESTS = ["scripts/test_mkc_deploy.sh", "scripts/test_cd_deploy.sh"]
REQUIRED_JOBS = [
    "backend", "backend-full", "frontend", "gitleaks", "dependency-scan", "docs", "image", "kind",
    "eval-gate",
]
BACKEND_FULL = "backend-full"
BACKEND_FULL_IF = "github.event_name == 'workflow_dispatch'"  # MKC-647: by hand only
PR_TYPES = ["opened", "synchronize", "reopened"]
PUBLISH_NEEDS = [j for j in REQUIRED_JOBS if j != BACKEND_FULL]  # MKC-647
EVAL_GATE = "eval-gate"
IMAGE_STEPS = {
    "scripts/compose_smoke.sh": "run the Compose smoke test",
    "grype": "scan the image with Grype",
    "--fail-on high": "fail the scan on high or critical (--fail-on high)",
    "linux/amd64,linux/arm64": "build linux/amd64,linux/arm64",
}
KIND_STEPS = {
    "helm lint --strict": "lint the chart (helm lint --strict)",
    "scripts/kind_smoke.sh": "run the kind smoke test",
    "sha256sum -c": "check the Helm, kind and kubectl downloads (sha256sum -c)",
}

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?([^\s'\"#]+)", re.MULTILINE)
PINNED_ACTION = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
PINNED_IMAGE = re.compile(r"^docker://.+@sha256:[0-9a-f]{64}$")
TOP_PERMISSIONS = re.compile(r"^permissions:\s*\n\s+contents:\s*read\s*$", re.MULTILINE)
# secrets.X, secrets['X'] and `secrets: inherit` for reusable workflows.
SECRETS = re.compile(r"\bsecrets\s*[.\[]|^\s*secrets:\s*inherit\b", re.MULTILINE)
# All secrets handed over at once: never, not even in cd.yml.
ALL_SECRETS = re.compile(r"toJSON\(\s*secrets\s*\)|^\s*secrets:\s*inherit\b", re.MULTILINE)
# Any `<scope>: write` or `permissions: write-all`, top-level or per job.
WRITE_PERMISSION = re.compile(r":\s*write(-all)?\s*$", re.MULTILINE)
# The gitleaks scan range (MKC-360): `--log-opts HEAD` or `--log-opts=HEAD`, quoted or not.
GITLEAKS_RANGE = re.compile(r"--log-opts(?:=|\s+)[\"']?HEAD[\"']?(?=\s|$)")
# The range self-test's repo: the target of its `git init` command, a path under /tmp/. The
# words after `git init` up to the line's end; `_git_init_args` stops them at the command's end.
GITLEAKS_INIT = re.compile(r"\bgit init\b([^\n]*)")
# `git init` options that take a value as the next word (MKC-439).
GIT_INIT_VALUE_OPTIONS = {"-b", "--initial-branch", "--template", "--separate-git-dir",
                          "--object-format", "--ref-format"}
# Words that end a shell command: a later word belongs to another command.
SHELL_COMMAND_ENDS = {";", "&&", "||", "|", "|&", "&"}
# A redirect word: `>`, `>>`, `2>`, `&>`, `<`, `2>&1`; group 1 is its target when attached.
SHELL_REDIRECT = re.compile(r"^\d*(?:>>?|<|&>>?|>&)(.*)$")
# `gitleaks git` in any spelling: more blanks, a tab, flags between the binary and `git`.
# Group 1 is the binary's path as written.
GITLEAKS_GIT = re.compile(r"(\S*gitleaks)[ \t]+(?:-\S+[ \t]+)*git\b")
# The self-tests build the fake key at runtime from two parts, so no file contains it.
GITLEAKS_KEY = '"ghp_" "$suffix"'
# The Vercel CLI install (MKC-310): the pinned version, each attempt under its own timeout.
VERCEL_CLI_INSTALL = "npm install --global --ignore-scripts vercel@65.14.0"
# Groups: the `-k` grace (number, unit; empty without `-k`), then the limit (number, unit).
VERCEL_CLI_TIMEOUT = re.compile(
    r"\btimeout\s+(?:-k\s+(\d+)([smh]?)\s+)?(\d+)\s*([smh]?)\s+npm install\b")
# An install as the condition of an `if`, so a failed attempt does not end a `bash -e` step.
VERCEL_CLI_IF = re.compile(r"^\s*(?:el)?if\s[^\n;]*\bnpm install\b[^\n;]*;\s*then\b", re.MULTILINE)
# A `!` before the install in that condition: the `then` branch would run on a failed install.
VERCEL_CLI_NEGATED = re.compile(
    r"^\s*(?:el)?if\s(?:[^\n;]*\s)?!\s[^\n;]*\bnpm install\b", re.MULTILINE)
# A pipe after an install (`| cat`, `|& tee`; not `||`): without `pipefail` the `if` reads the
# pipe's last command, so a failed install would count as a success (MKC-439).
VERCEL_CLI_PIPE = re.compile(r"\bnpm install\b[^\n;]*?(?<!\|)\|(?!\|)")
VERCEL_CLI_LOOP =re.compile(r"\bfor\s+\w+\s+in\s+([\d ]+?)\s*;")
VERCEL_CLI_ATTEMPTS = 2
TIME_UNITS = {"": 1, "s": 1, "m": 60, "h": 3600}
PUBLISH_JOB = "publish"
# MKC-494: a backend docker/build-push-action step and its no-cache-filters list.
BUILD_PUSH = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?docker/build-push-action@", re.MULTILINE)
BACKEND_CONTEXT = re.compile(r"^\s*context:\s*['\"]?backend['\"]?\s*$", re.MULTILINE)
NO_CACHE_FILTERS = re.compile(r"^\s*no-cache-filters:[ \t]*([^\n]*)$", re.MULTILINE)
# MKC-60: the monthly restore test.
RESTORE = WORKFLOWS / "restore-test.yml"
RESTORE_SECRET = "MKC_BACKUP_READ_URL"
RESTORE_ENVIRONMENT = "restore-test"
RESTORE_SCRIPT = "scripts/restore_test.sh"
# MKC-520: the script step's whole command, nothing before or after it.
RESTORE_RUN = f"bash {RESTORE_SCRIPT}"
RESTORE_TRIGGERS = {"schedule", "workflow_dispatch"}
# The one allowed spelling: an `env:` key whose value is exactly the read secret.
RESTORE_SECRET_LINE = re.compile(
    rf"^(\s+)[A-Za-z_][A-Za-z0-9_]*:\s*\$\{{\{{\s*secrets\.{RESTORE_SECRET}\s*\}}\}}\s*$")
# Uploads that would take a file off the runner (G3), by action name.
RESTORE_UPLOADS = ("actions/upload-artifact", "actions/cache", "actions/upload-pages-artifact")
# A step's `run:` key: on the step's `- ` line or at the step's key indent (8 spaces).
RUN_KEY = re.compile(r"^(?:      - |        )run:[ \t]*(.*?)[ \t]*$")
STEP_KEY_INDENT = 8
# A `shell:` key in any form: a step's, a job's or the workflow's `defaults: run:`, block or
# flow style (`defaults: {run: {shell: bash}}`).
SHELL_KEY = re.compile(r"\bshell\s*:")
# The workflow's top-level `defaults:` block (MKC-520, ruling G-6).
TOP_DEFAULTS = re.compile(r"^defaults:([^\n]*)\n((?:[ \t]+[^\n]*\n|[ \t]*\n)*)", re.MULTILINE)
# MKC-520 (ruling G-13): the gate step's whole command, nothing before or after it.
GATE_COMMAND = 'uv run mkc eval gate --base origin/main --event "$GITHUB_EVENT_PATH"'
# YAML spellings the text reader can't see (ruling G-17), refused anywhere in `ci.yml` and
# `restore-test.yml` outside a scalar's text (MKC-548, rulings H-16-1, H-16-2, H-16-5).
# `_YamlReader` names each one it finds by its kind.
UNREAD_YAML = {
    "quoted": "no quoted key ('\"shell\":', also after '{' or ','): the check reads plain keys "
              "only",
    "complex": "no '? ' complex key (nor a flow collection as a key): the check reads plain "
               "'key:' lines only",
    "anchor": "no YAML anchor ('&name') or alias ('*name'): the check reads each key where it "
              "is written",
    "tag": "no YAML tag ('!!str needs:', '!x', '!'): the check reads untagged keys only, and "
           "how GitHub reads a tagged key is not tested (fail closed)",
    "unread": "YAML the check can't read (an unclosed quote or bracket, a directive, a tab "
              "indent, or a node starting with ',', ']', '}', '%', '@' or '`')",
}
# Layouts the step reader does not read (ruling G-14), so they fail closed: two or more
# spaces after a step's dash, a flow-style step (`- {run: ...}`), steps at the `steps:`
# key's own indent, a flow-style `steps: [...]`.
UNREAD_STEPS = re.compile(r"^[ \t]*-[ \t]{2,}\S|^[ \t]*-[ \t]*\{|^    - |^    steps:[ \t]*\S",
                          re.MULTILINE)
PUBLISH_GUARD = (
    "github.event_name == 'push' && github.ref == 'refs/heads/main'"
    " && github.repository == 'qamran/Messkonzept-Copilot'"
)


def _strip_comments(text: str) -> str:
    return "\n".join(line.split(" #", 1)[0] if not line.lstrip().startswith("#") else ""
                     for line in text.splitlines())


def workflow_problems(path: Path, rel: str) -> list[str]:
    text = _strip_comments(path.read_text(encoding="utf-8"))
    found: list[str] = []
    if "pull_request_target" in text:
        found.append(f"{rel}: uses pull_request_target")
    if ALL_SECRETS.search(text):
        found.append(f"{rel}: hands over all secrets (toJSON(secrets) / secrets: inherit)")
    if SECRETS.search(text) and rel not in (CD.as_posix(), RESTORE.as_posix()):
        found.append(f"{rel}: uses secrets; only cd.yml may (in the production environment), "
                     f"and restore-test.yml only {RESTORE_SECRET}")
    if WRITE_PERMISSION.search(_without_allowed_publish(text, rel)):
        found.append(f"{rel}: grants a write permission; CI is read-only")
    if re.search(r"^\s*paths(-ignore)?:", text, re.MULTILINE):
        found.append(f"{rel}: has a paths filter; required checks must always run")
    if not TOP_PERMISSIONS.search(text):
        found.append(f"{rel}: needs top-level 'permissions:' with 'contents: read'")
    for ref in USES.findall(text):
        if ref.startswith("./"):
            continue
        if not (PINNED_ACTION.match(ref) or PINNED_IMAGE.match(ref)):
            found.append(f"{rel}: '{ref}' is not pinned to a commit SHA or digest")
    return found


def _without_allowed_publish(text: str, rel: str) -> str:
    """Drop the one allowed `packages: write` line: in ci.yml's publish job, with the guard."""
    if rel != CI.as_posix():
        return text
    job = job_text(text, PUBLISH_JOB)
    if not re.search(rf"^    if:\s*{re.escape(PUBLISH_GUARD)}\s*$", job, re.MULTILINE):
        return text
    allowed = re.sub(r"^      packages:\s*write\s*$", "", job, count=1, flags=re.MULTILINE)
    # job_text matches on text + newline (the job may end the file without one).
    return (text + "\n").replace(job, allowed, 1)


def ci_jobs(text: str) -> set[str]:
    jobs = re.search(r"^jobs:\s*\n((?:[ \t].*\n|\s*\n)*)", text + "\n", re.MULTILINE)
    if not jobs:
        return set()
    return set(re.findall(r"^  ([\w-]+):", jobs.group(1), re.MULTILINE))


def problems(root: Path = ROOT) -> list[str]:
    ci = root / CI
    if not ci.is_file():
        return [f"{CI.as_posix()}: file missing"]
    found: list[str] = []
    for path in sorted((root / WORKFLOWS).glob("*.y*ml")):
        found += workflow_problems(path, path.relative_to(root).as_posix())
    jobs = ci_jobs(ci.read_text(encoding="utf-8"))
    found += [f"{CI.as_posix()}: job '{job}' missing" for job in REQUIRED_JOBS if job not in jobs]
    scan = job_text(ci.read_text(encoding="utf-8"), "dependency-scan")
    if "dependency-scan" in jobs and not re.search(r"\bnpm audit\b", _strip_comments(scan)):
        found.append(f"{CI.as_posix()}: job 'dependency-scan' must run 'npm audit'")
    image = _strip_comments(job_text(ci.read_text(encoding="utf-8"), "image"))
    if "image" in jobs:
        found += [f"{CI.as_posix()}: job 'image' must {what}"
                  for needle, what in IMAGE_STEPS.items() if needle not in image]
    kind = _strip_comments(job_text(ci.read_text(encoding="utf-8"), "kind"))
    if "kind" in jobs:
        found += [f"{CI.as_posix()}: job 'kind' must {what}"
                  for needle, what in KIND_STEPS.items() if needle not in kind]
    if "gitleaks" in jobs:
        found += gitleaks_problems(ci.read_text(encoding="utf-8"))
    found += _publish_needs_problems(ci.read_text(encoding="utf-8"))
    found += backend_tests_problems(ci.read_text(encoding="utf-8"))
    found += eval_gate_problems(ci.read_text(encoding="utf-8"))
    found += build_cache_problems(ci.read_text(encoding="utf-8"))
    ci_text = _strip_comments(ci.read_text(encoding="utf-8"))
    found += [f"{CI.as_posix()}: must run {test}" for test in DEPLOY_TESTS if test not in ci_text]
    found += cd_problems(root)
    found += restore_problems(root)
    return found


def restore_problems(root: Path = ROOT) -> list[str]:
    """Rules for the monthly restore test (MKC-60, decision 229)."""
    rel = RESTORE.as_posix()
    path = root / RESTORE
    if not path.is_file():
        return [f"{rel}: file missing (the monthly restore test, MKC-60)"]
    raw = path.read_text(encoding="utf-8")
    text = _strip_comments(raw)
    found = [f"{rel}: {p}" for p in _restore_trigger_problems(text)]
    found += [f"{rel}: {p}" for p in _restore_secret_problems(text)]
    in_jobs = sum(len(SECRETS.findall(job_text(text, job))) for job in ci_jobs(text))
    if len(SECRETS.findall(text)) != in_jobs:
        found.append(f"{rel}: the read link may only be read inside a job (in its environment), "
                     "not in the workflow's top-level env")
    if re.search(r"\bcontinue-on-error\b", text):
        found.append(f"{rel}: no 'continue-on-error': a failed restore must fail the run")
    found += [f"{rel}: {p}" for p in _unread_yaml_problems(raw)]
    if SHELL_KEY.search(text):
        found.append(f"{rel}: no 'shell:' override (step, job or workflow 'defaults'): "
                     f"{RESTORE_SCRIPT} runs in GitHub's default 'bash -e'")
    for ref in USES.findall(text):
        if ref.split("@", 1)[0].startswith(RESTORE_UPLOADS):
            found.append(f"{rel}: '{ref}' would take a file off the runner (public repo)")
    jobs = ci_jobs(text)
    if not jobs:
        found.append(f"{rel}: has no jobs")
    script_steps = 0
    for job in sorted(jobs):
        body = job_text(text, job)
        guard = re.search(r"^    if:\s*(.+?)\s*$", body, re.MULTILINE)
        condition = guard.group(1) if guard else ""
        if condition.startswith("${{") and condition.endswith("}}"):
            condition = condition[3:-2].strip()
        if condition != HOME_GUARD:
            found.append(f"{rel}: job '{job}' needs exactly 'if: {HOME_GUARD}'")
        if SECRETS.search(body) and not re.search(
                rf"^    environment:\s*{re.escape(RESTORE_ENVIRONMENT)}\s*$", body, re.MULTILINE):
            found.append(f"{rel}: job '{job}' reads the read link outside the "
                         f"'{RESTORE_ENVIRONMENT}' environment")
        found += [f"{rel}: job '{job}': {p}" for p in _layout_problems(body)]
        steps = _steps(body)
        runs = [s for s in steps if RESTORE_SCRIPT in s]
        script_steps += len(runs)
        if SECRETS.search(re.split(r"^(?=      - )", body, maxsplit=1, flags=re.MULTILINE)[0]):
            found.append(f"{rel}: job '{job}' hands the read link to the whole job; only the "
                         f"'env:' of the step that runs {RESTORE_SCRIPT} may")
        if any(SECRETS.search(s) for s in steps if s not in runs):
            found.append(f"{rel}: job '{job}': only the step that runs {RESTORE_SCRIPT} may "
                         "get the read link")
        for step in runs:
            if re.search(r"^      - if:|^        if:", step, re.MULTILINE):
                found.append(f"{rel}: the step that runs {RESTORE_SCRIPT} must have no 'if:'")
            if _run_command(step) != RESTORE_RUN:
                found.append(f"{rel}: the step that runs {RESTORE_SCRIPT} must run exactly "
                             f"'{RESTORE_RUN}' (no second command, pipe or 'exit 0': nothing "
                             "may mask its exit code or use the read link)")
        if runs and not _removes_download(steps[-1]):
            found.append(f"{rel}: job '{job}': the last step must remove the download "
                         "('if: always()' and 'rm')")
    if script_steps != 1:
        found.append(f"{rel}: exactly one step must run {RESTORE_SCRIPT}, found {script_steps}")
    return found


def _restore_trigger_problems(text: str) -> list[str]:
    """`on:` lists exactly `schedule` (one cron line) and `workflow_dispatch`."""
    block = re.search(r"^on:[ \t]*(\S.*)?\n((?:[ \t]+\S.*\n|[ \t]*\n)*)", text + "\n",
                      re.MULTILINE)
    if not block or block.group(1):
        return ["'on:' must be a block with 'schedule' and 'workflow_dispatch' only"]
    events = set(re.findall(r"^  ([\w-]+):", block.group(2), re.MULTILINE))
    found = []
    if events != RESTORE_TRIGGERS:
        found.append(f"must run only on {sorted(RESTORE_TRIGGERS)} (never on a PR or a push), "
                     f"found {sorted(events)}")
    crons = re.findall(r"^\s*-\s*cron:[ \t]*(.*?)[ \t]*$", block.group(2), re.MULTILINE)
    if len(crons) != 1:
        found.append("the schedule needs exactly one cron line (monthly)")
    found += [p for cron in crons if (p := _monthly_cron_problem(cron.strip("'\"")))]
    lines = block.group(2).splitlines()
    for number, line in enumerate(lines):
        if not re.match(r"^\s*-\s*cron:", line):
            continue
        after = next((n for n in lines[number + 1:] if n.strip()), "")
        if after and len(after) - len(after.lstrip()) > line.index("cron"):
            found.append("the cron line must not continue on the next line (YAML would add "
                         "the deeper line to the cron)")
    return found


def _monthly_cron_problem(cron: str) -> str:
    """The cron fires every month (MKC-520, ruling G-8), else the problem ('' when it does).

    One number each for minute (0-59), hour (0-23) and day of the month (1-28: every month has
    it); the month `*` or `1-12`; the weekday `*` (a weekday would combine with the day).
    """
    fields = cron.split()
    if len(fields) == 5:
        minute, hour, day, month, weekday = fields
        if (_one_number(minute, 0, 59) and _one_number(hour, 0, 23) and _one_number(day, 1, 28)
                and month in ("*", "1-12") and weekday == "*"):
            return ""
    return (f"the cron '{cron}' must fire every month: five fields, one minute (0-59), one hour "
            "(0-23), one day of the month (1-28), month '*' or '1-12', weekday '*'")


def _one_number(field: str, low: int, high: int) -> bool:
    # [0-9], not \d: \d and int() accept non-ASCII digits, which cron does not.
    return bool(re.fullmatch(r"[0-9]{1,2}", field)) and low <= int(field) <= high


def _restore_secret_problems(text: str) -> list[str]:
    """Only the read link, only as an `env:` value (never in `run:`, `with:` or argv)."""
    found = []
    lines = text.splitlines()
    for number, line in enumerate(lines):
        if not re.search(r"\bsecrets\b", line):
            continue
        match = RESTORE_SECRET_LINE.match(line)
        if not match:
            found.append(f"only '${{{{ secrets.{RESTORE_SECRET} }}}}' as an env value may name "
                         f"secrets (line {number + 1})")
            continue
        indent = len(match.group(1))
        parent = next((p for p in reversed(lines[:number])
                       if p.strip() and len(p) - len(p.lstrip()) < indent), "")
        if not re.fullmatch(r"\s*env:\s*", parent):
            found.append(f"{RESTORE_SECRET} may only be handed over in an 'env:' block "
                         f"(line {number + 1})")
    return found


def _run_command(step: str) -> str | None:
    """The command of a step's `run:`, its lines joined by newlines; None without one.

    A block scalar (`run: |`, `run: >`) is its deeper lines; a plain scalar is its value plus
    any deeper line after it (YAML continues it there), so no command hides on the next line.
    """
    lines = step.splitlines()
    for number, line in enumerate(lines):
        match = RUN_KEY.match(line)
        if not match:
            continue
        rest: list[str] = []
        for after in lines[number + 1:]:
            if after.strip() and len(after) - len(after.lstrip()) <= STEP_KEY_INDENT:
                break
            rest.append(after.strip())
        value = match.group(1)
        parts = rest if value[:1] in ("|", ">") else [value, *rest]
        return "\n".join(part for part in parts if part)
    return None


def _layout_problems(text: str) -> list[str]:
    """Layouts the step reader does not read, refused so a rule can't fail open (G-14)."""
    found = []
    if UNREAD_STEPS.search(text):
        found.append("write each step as '      - key: value' (one space after the dash, block "
                     "style, steps indented under 'steps:'): the check reads that layout only")
    return found


def _unread_yaml_problems(text: str) -> list[str]:
    """YAML spellings a text rule can't see, refused in the whole file (ruling G-17).

    Read from the YAML structure (MKC-548): the text of a scalar (a `run: |` script, a plain
    `run: ls *tmp`, a quoted value) is never read as keys. Pass the file's raw text.
    """
    kinds = _YamlReader(text).read()
    return [message for kind, message in UNREAD_YAML.items() if kind in kinds]


TOKEN_KINDS = {"!": "tag", "&": "anchor", "*": "anchor"}
# In a flow collection a `:` followed by one of these (or the line's end) is a value indicator.
FLOW_STOP = " \t,[]{}"


class _YamlReader:
    """A workflow's YAML structure, read with the standard library (MKC-548).

    It walks the text as YAML does and skips the text of every scalar: a block scalar's lines
    (`|`, `>`, with their indicators), a quoted scalar (over several lines too) and a plain
    scalar (with its continuation lines, also inside a flow collection). In what is left, the
    structure, it notes the spellings the text rules can't see (the kinds of `UNREAD_YAML`):
    a quoted key, a `? ` key or a flow collection as a key, an anchor or alias, a tag on any
    node, and text it can't read. A block or plain scalar ends at the first line not deeper
    than the column of the key or indicator that owns it (after a `- `, the key's column, not
    the dash's; for a value on the line after `a:`, the column of `a`). A node that is no key
    and starts a line with no owner waiting on the line before can't be placed, so it is
    `unread` (only a whole document that is one scalar does that; a workflow never does).
    """

    def __init__(self, text: str) -> None:
        self.lines = text.splitlines()
        self.found: set[str] = set()

    def read(self) -> set[str]:
        number, waiting = 0, None
        while number < len(self.lines):
            line = self.lines[number]
            content = line.lstrip(" ")
            if not content.strip() or content.startswith("#"):
                number += 1
            elif content.startswith("\t"):
                self.found.add("unread")
                number, waiting = number + 1, None
            elif re.match(r"(?:---|\.\.\.)(?:[ \t]|$)", line):
                number, waiting = self._nodes(number, 3, -1)
            else:
                number, waiting = self._nodes(number, len(line) - len(content), waiting)
        return self.found

    def _nodes(self, number: int, col: int, waiting: int | None) -> tuple[int, int | None]:
        """Read the nodes of one block line from `col` on.

        Returns the next line to read and, when the line ends with a key, an indicator or a
        property still waiting for its node (`a:`, `- `, `a: &x`), the column that owns that
        node. `waiting` is that column from the line before: a node that is not a key and
        starts this line belongs to it (`a:` then `  b`), so its plain scalar goes on over the
        lines deeper than that column; with no such column the line can't be read.
        """
        owner, first, pending, in_value = waiting, True, False, False
        while True:
            line = self.lines[number]
            col = _skip_blanks(line, col)
            if col >= len(line) or line[col] == "#":
                return number + 1, owner if pending else None
            char, after = line[col], line[col + 1:col + 2]
            if char in "-?:" and after in ("", " ", "\t"):
                if char == "?":
                    self.found.add("complex")
                owner, col, first, pending, in_value = col, col + 1, False, True, False
                continue
            if char in "!&":  # a property: the node follows it
                self.found.add(TOKEN_KINDS[char])
                col, pending = _token_end(line, col, flow=False), True
                continue
            if char in ",]}%@`":
                self.found.add("unread")
                return number + 1, None
            key = False
            if char in "\"'[{":
                start = number
                end = self._quoted(number, col) if char in "\"'" else self._flow(number, col)
                if end is None:
                    return len(self.lines), None
                number, end_col = end
                line = self.lines[number]
                colon = _skip_blanks(line, end_col)
                key = line[colon:colon + 1] == ":"
                if key:
                    self.found.add("quoted" if char in "\"'" else "complex")
                    owner = col if number == start else owner
                    end_col = colon + 1
            elif char not in "|>" and char != "*":
                end, key = _plain_end(line, col, in_value)
                if key:
                    owner, end_col = col, end + 1
            if key:
                col, first, pending, in_value = end_col, False, True, True
                continue
            # A node that is no key: it needs an owner (on this line, or the line before).
            if first and (owner is None or col <= owner):
                self.found.add("unread")
                return number + 1, None
            if char in "|>":
                return self._block_scalar(number, col, owner), None
            if char == "*":
                self.found.add("anchor")
                col, pending = _token_end(line, col, flow=False), False
            elif char in "\"'[{":
                col, pending = end_col, False
            elif end < len(line):
                return number + 1, None
            else:
                return self._continued(number + 1, owner), None

    def _block_scalar(self, number: int, col: int, owner: int) -> int:
        """Skip a block scalar's lines; return the first line after it."""
        header = re.match(r"[|>]([1-9+-]*)(?:[ \t]+#.*|[ \t]*)$", self.lines[number][col:])
        if not header:
            self.found.add("unread")
            return number + 1
        digits = [d for d in header.group(1) if d.isdigit()]
        indent = owner + int(digits[0]) if digits else None
        number += 1
        while number < len(self.lines):
            line = self.lines[number]
            content = line.lstrip(" ")
            if content.strip():
                deep = len(line) - len(content)
                if indent is None:
                    if deep <= owner:
                        return number
                    indent = deep
                if deep < indent:
                    return number
            number += 1
        return number

    def _continued(self, number: int, owner: int) -> int:
        """Skip a plain scalar's deeper continuation lines; return the first line after."""
        while number < len(self.lines):
            line = self.lines[number]
            content = line.lstrip(" ")
            if content.strip():
                if len(line) - len(content) <= owner or content.startswith("#"):
                    return number
                if re.search(r"[ \t]#", content):
                    return number + 1
            number += 1
        return number

    def _quoted(self, number: int, col: int) -> tuple[int, int] | None:
        """The line and column after the quoted scalar at `col`; None when it never closes."""
        quote, col = self.lines[number][col], col + 1
        while number < len(self.lines):
            line = self.lines[number]
            while col < len(line):
                escaped = line[col] == "\\" if quote == '"' else line.startswith("''", col)
                if escaped:
                    col += 2
                elif line[col] == quote:
                    return number, col + 1
                else:
                    col += 1
            number, col = number + 1, 0
        self.found.add("unread")
        return None

    def _flow(self, number: int, col: int) -> tuple[int, int] | None:
        """The line and column after the flow collection at `col`; None when it never closes.

        A plain scalar that reaches a line's end goes on over the next line (`{A: b` then
        `  'c}` is `b 'c`), up to a `,`, a bracket, a `: ` or a comment.
        """
        depth, plain = 0, False
        while number < len(self.lines):
            line = self.lines[number]
            if plain:
                col = _skip_blanks(line, col)
                if col >= len(line):
                    number, col = number + 1, 0
                    continue
                char, after = line[col], line[col + 1:col + 2]
                if not (char in ",[]{}#" or (char == ":" and (after == "" or after in FLOW_STOP))):
                    col = _flow_plain_end(line, col)
                plain = col >= len(line)
            while col < len(line):
                char, after = line[col], line[col + 1:col + 2]
                if char in " \t,":
                    col += 1
                elif char == "#" and (col == 0 or line[col - 1] in " \t"):
                    break
                elif char in "[{]}":
                    depth, col = depth + (1 if char in "[{" else -1), col + 1
                    if depth == 0:
                        return number, col
                elif char in "?:" and (after == "" or after in FLOW_STOP):
                    if char == "?":
                        self.found.add("complex")
                    col += 1
                elif char in TOKEN_KINDS:
                    self.found.add(TOKEN_KINDS[char])
                    col = _token_end(line, col, flow=True)
                elif char in "\"'":
                    end = self._quoted(number, col)
                    if end is None:
                        return None
                    number, col = end
                    line = self.lines[number]
                    colon = _skip_blanks(line, col)
                    if line[colon:colon + 1] == ":":
                        self.found.add("quoted")
                elif char in "|>%@`":
                    self.found.add("unread")
                    col += 1
                else:
                    col = _flow_plain_end(line, col)
                    plain = col >= len(line)
            number, col = number + 1, 0
        self.found.add("unread")
        return None


def _skip_blanks(line: str, col: int) -> int:
    while col < len(line) and line[col] in " \t":
        col += 1
    return col


def _token_end(line: str, col: int, flow: bool) -> int:
    """Where a tag, anchor or alias token ends (a verbatim tag `!<...>` at its `>`)."""
    if line.startswith("!<", col):
        close = line.find(">", col)
        return len(line) if close == -1 else close + 1
    stops = " \t,[]{}" if flow else " \t"
    col += 1
    while col < len(line) and line[col] not in stops:
        col += 1
    return col


def _plain_end(line: str, col: int, in_value: bool) -> tuple[int, bool]:
    """Where a plain scalar in a block line ends, and whether it is a key (`key: `).

    A value (after `key: `) runs to a comment or the line's end: no scalar value is read as
    a key (ruling H-16-5).
    """
    for index in range(col + 1, len(line)):
        char = line[index]
        if char == "#" and line[index - 1] in " \t":
            return index, False
        if char == ":" and not in_value and line[index + 1:index + 2] in ("", " ", "\t"):
            return index, True
    return len(line), False


def _flow_plain_end(line: str, col: int) -> int:
    """Where a plain scalar inside a flow collection ends."""
    for index in range(col + 1, len(line)):
        char, after = line[index], line[index + 1:index + 2]
        if char in ",[]{}" or (char == "#" and line[index - 1] in " \t"):
            return index
        if char == ":" and (after == "" or after in FLOW_STOP):
            return index
    return len(line)


def _removes_download(step: str) -> bool:
    condition = re.search(r"^(?:      - |        )if:\s*(.+?)\s*$", step, re.MULTILINE)
    value = condition.group(1).replace(" ", "") if condition else ""
    return value in ("always()", "${{always()}}") and bool(re.search(r"\brm\b", step))


def cd_problems(root: Path = ROOT) -> list[str]:
    """Rules for the deploy workflow (MKC-10.4)."""
    rel = CD.as_posix()
    path = root / CD
    if not path.is_file():
        return [f"{rel}: file missing"]
    text = _strip_comments(path.read_text(encoding="utf-8"))
    found: list[str] = []
    trigger = re.search(r"^on:[ \t]*\n(?:[ \t]+\S.*\n|[ \t]*\n)*", text + "\n", re.MULTILINE)
    lines = [line.rstrip() for line in (trigger.group(0) if trigger else "").splitlines()]
    if "\n".join(line for line in lines if line) + "\n" != CD_TRIGGER:
        found.append(f"{rel}: must run on push to main only (exactly {CD_TRIGGER!r})")
    if not re.search(r"^  cancel-in-progress:\s*false\s*$", text, re.MULTILINE):
        found.append(f"{rel}: concurrency must not cancel a running deploy")
    jobs = ci_jobs(text)
    for job in sorted(jobs):
        body = job_text(text, job)
        guard = re.search(r"^    if:\s*(.+)$", body, re.MULTILINE)
        if not guard or HOME_GUARD not in guard.group(1):
            found.append(f"{rel}: job '{job}' needs 'if: {HOME_GUARD}'")
        in_production = re.search(r"^    environment:\s*production\s*$", body, re.MULTILINE)
        if SECRETS.search(body) and not in_production:
            found.append(f"{rel}: job '{job}' reads secrets outside the production environment")
    if "scripts/cd_deploy.sh" not in job_text(text, "backend"):
        found.append(f"{rel}: job 'backend' must run scripts/cd_deploy.sh")
    frontend = job_text(text, "frontend")
    needs = re.search(r"^    needs:\s*\[?([^\]\n]*)", frontend, re.MULTILINE)
    if not needs or "backend" not in {n.strip() for n in needs.group(1).split(",")}:
        found.append(f"{rel}: job 'frontend' must need 'backend' (backend deploys first)")
    if "vercel deploy --prebuilt --prod" not in frontend:
        found.append(f"{rel}: job 'frontend' must run 'vercel deploy --prebuilt --prod'")
    found += [f"{rel}: job 'frontend': {p}" for p in vercel_cli_problems(frontend)]
    return found


def vercel_cli_problems(job: str) -> list[str]:
    """The Vercel CLI install times out and retries once, inside its step (MKC-310).

    A step `timeout-minutes` alone stops the step and retries nothing, so each attempt runs
    under its own `timeout`; the step limit covers both attempts and leaves the job room.
    `job` is the frontend job's text with comments stripped.
    """
    steps = [s for s in _steps(job) if "vercel cli" in _step_name(s).lower()]
    if len(steps) != 1:
        return [f"needs exactly one 'Vercel CLI' install step, found {len(steps)}"]
    step = steps[0]
    installs = len(re.findall(r"npm install\b", step))
    if not installs:
        return ["the Vercel CLI step must run 'npm install'"]
    found: list[str] = []
    pinned = len(re.findall(re.escape(VERCEL_CLI_INSTALL) + r"(?![\w.-])", step))
    if pinned != installs:
        found.append(f"every Vercel CLI install must be '{VERCEL_CLI_INSTALL}'")
    timed = VERCEL_CLI_TIMEOUT.findall(step)
    limits = {int(n) * TIME_UNITS[u] for _, _, n, u in timed}
    graces = [int(k) * TIME_UNITS[ku] for k, ku, _, _ in timed if k and int(k)]
    if len(timed) != installs or len(limits) != 1:
        found.append("every Vercel CLI install attempt needs one inner 'timeout <n> npm install'")
    elif not 60 <= min(limits) <= 600:
        found.append("the Vercel CLI inner timeout must be 1 to 10 minutes")
    if len(graces) != len(timed):
        found.append("every Vercel CLI inner timeout needs a kill grace above 0 ('timeout -k "
                     "<grace> <n> npm install'): an npm that ignores SIGTERM is never retried")
    if len(VERCEL_CLI_IF.findall(step)) != installs:
        found.append("every Vercel CLI install must be the condition of an 'if ...; then': "
                     "a bare failed install ends the step, so nothing retries")
    if VERCEL_CLI_NEGATED.search(step):
        found.append("a Vercel CLI install must not be a negated condition ('if ! ...'): "
                     "its 'then' branch would run on a failed install")
    if VERCEL_CLI_PIPE.search(step):
        found.append("a Vercel CLI install must not pipe its output ('... | cat'): without "
                     "pipefail the 'if' reads the pipe's last command, not the install")
    loop = VERCEL_CLI_LOOP.search(step)
    attempts = installs * (len(loop.group(1).split()) if loop else 1)
    if attempts != VERCEL_CLI_ATTEMPTS:
        found.append(f"the Vercel CLI install needs {VERCEL_CLI_ATTEMPTS} attempts, not {attempts}")
    last = step.rfind("done") if loop else step.rfind("npm install")
    if not re.search(r"\bexit 1\b", step[last:]):
        found.append("the Vercel CLI step must 'exit 1' after the last attempt")
    if "|| true" in step or "continue-on-error" in step:
        found.append("the Vercel CLI step must not ignore a failed install")
    step_limit = re.search(r"^        timeout-minutes:\s*(\d+)\s*$", step, re.MULTILINE)
    job_limit = re.search(r"^    timeout-minutes:\s*(\d+)\s*$", job, re.MULTILINE)
    if not step_limit:
        found.append("the Vercel CLI step needs its own timeout-minutes")
    elif len(limits) == 1 and int(step_limit.group(1)) * 60 <= attempts * (
            min(limits) + max(graces, default=0)):
        found.append("the Vercel CLI step timeout-minutes must be above both attempts")
    if step_limit and (not job_limit or int(step_limit.group(1)) >= int(job_limit.group(1))):
        found.append("the Vercel CLI step timeout-minutes must be below the job's")
    return found


def _steps(job: str) -> list[str]:
    """A job's steps, each from its `- ` line to the next one."""
    parts = re.split(r"^(?=      - )", job, flags=re.MULTILINE)
    return [p for p in parts if p.startswith("      - ")]


def _step_name(step: str) -> str:
    match = re.search(r"^      - name:\s*(.+)$", step, re.MULTILINE)
    return match.group(1).strip() if match else ""


def gitleaks_problems(text: str) -> list[str]:
    """The gitleaks job scans HEAD's history only, after two self-tests (MKC-360)."""
    job = job_text(text, "gitleaks")
    code = _strip_comments(job)
    where = f"{CI.as_posix()}: job 'gitleaks'"
    found: list[str] = []
    commands = _gitleaks_git_lines(re.sub(r"\\\n\s*", " ", code))
    if any(len(re.findall(r"--log-opts\b", c)) > 1 for c in commands):
        found.append(f"{where}: a 'gitleaks git' line has a repeated --log-opts "
                     "(gitleaks keeps only the last one)")
    if re.search(r"github\.(event|base_ref|head_ref)", code):
        found.append(f"{where}: the scan range must not depend on the event (gitleaks scans HEAD)")
    if re.search(r"^    if:", code, re.MULTILINE):
        found.append(f"{where}: must run on every event (no 'if:'), so pushes to main scan too")
    if not re.search(r"fetch-depth:\s*0\b", code):
        found.append(f"{where}: needs 'fetch-depth: 0' so gitleaks scans HEAD's full history")
    steps = [(_step_name(s), _strip_comments(s)) for s in _steps(job)]
    names = [name for name, _ in steps]
    scans = [(n, c) for n, c in steps if re.search(GITLEAKS_GIT.pattern + r"[ \t]+\.", c)]
    flag = None
    if len(scans) != 1:
        found.append(f"{where}: needs exactly one gitleaks scan step ('gitleaks git .')")
    else:
        name, scan = scans[0]
        match = GITLEAKS_RANGE.search(scan)
        flag = match.group(0) if match else None
        if not flag or "--all" in scan or re.search(r"--log-opts\S*\s*\S*\.\.", scan):
            found.append(f"{where}: the gitleaks scan must cover only the checked-out HEAD "
                         "('--log-opts HEAD'), not --all or another range")
        if re.search(r"^      - if:|^        if:", scan, re.MULTILINE):
            found.append(f"{where}: the gitleaks scan step must have no 'if:'")
    self_tests = [(n, c) for n, c in steps if n.lower().startswith("self-test")]
    first = [(n, c) for n, c in self_tests if "gitleaks dir" in c]
    ranged = [(n, c) for n, c in self_tests if "git init" in c]
    if len(first) != 1 or not _first_self_test_ok(first[0][1]):
        found.append(f"{where}: needs the gitleaks self-test that catches a fake key "
                     "('gitleaks dir', key built at runtime, exit 1 expected)")
    if len(ranged) != 1:
        found.append(f"{where}: needs the gitleaks range self-test (a throwaway repo under "
                     "/tmp/ with a key on a side branch)")
    else:
        found += [f"{where}: the gitleaks range self-test {p}"
                  for p in _range_self_test_problems(ranged[0][1], flag)]
    if scans and len(scans) == 1:
        scan_at = names.index(scans[0][0])
        for name, _ in first + ranged:
            if names.index(name) > scan_at:
                found.append(f"{where}: the gitleaks self-test '{name}' must run before the scan")
    return found


def _first_self_test_ok(code: str) -> bool:
    return (GITLEAKS_KEY in code and "gitleaks dir /tmp/" in code
            and bool(re.search(r'"\$\w+" -ne 1', code)))


def _range_self_test_problems(code: str, flag: str | None) -> list[str]:
    found: list[str] = []
    if "GITHUB_WORKSPACE" in code:
        found.append("must work in a throwaway repo under /tmp/, not in the checkout")
    binaries = {m.group(1) for m in GITLEAKS_GIT.finditer(code)}
    inits = [_git_init_args(words) for words in GITLEAKS_INIT.findall(code)]
    if not inits or not all(_git_init_ok(targets, git_dir, binaries)
                            for targets, git_dir in inits):
        found.append("must 'git init' its throwaway repo at one path under /tmp/ (not the "
                     "gitleaks binary's path)")
    if not re.search(r"git (?:-C \S+ )?(?:checkout -b|switch -c|branch)\b", code):
        found.append("must put the key on a side branch")
    if GITLEAKS_KEY not in code or not re.search(r"git (?:-C \S+ )?commit\b", code):
        found.append("must commit a key built at runtime")
    scans = _gitleaks_git_lines(code)
    if not flag or not any(flag in s for s in scans) or not re.search(r'"\$\w+" -ne 0', code):
        found.append("must scan with the scan step's exact range and expect exit 0")
    if not any(not GITLEAKS_RANGE.search(s) for s in scans) or not re.search(
            r'"\$\w+" -ne 1', code):
        found.append("needs a positive control: a scan without the range that must exit 1")
    return found


def _gitleaks_git_lines(code: str) -> list[str]:
    """Each `gitleaks git` command in any spelling, from the binary to the line's end."""
    return [code[m.start():].split("\n", 1)[0] for m in GITLEAKS_GIT.finditer(code)]


def _git_init_args(words: str) -> tuple[list[str], str | None]:
    """The operands of one `git init` and its `--separate-git-dir` value (MKC-439).

    `words` is the rest of the line after `git init`. Options and the values they take are
    skipped, redirects are dropped (`> /dev/null`, `2>&1`), and the command ends at `;`,
    `&&`, `||`, `|` or `&`.
    """
    targets: list[str] = []
    git_dir: str | None = None
    tokens = re.findall(r"&&|\|\||\|&|&>>?[^\s;|&]*|[;|&]|[^\s;|&]+(?:&\d+)?", words)
    i = 0
    while i < len(tokens):
        token = tokens[i]
        i += 1
        redirect = SHELL_REDIRECT.match(token)
        if token in SHELL_COMMAND_ENDS:
            break
        if redirect:
            i += 0 if redirect.group(1) else 1
        elif token in GIT_INIT_VALUE_OPTIONS:
            value = tokens[i] if i < len(tokens) else ""
            i += 1
            if token == "--separate-git-dir":
                git_dir = value
        elif token.startswith("--separate-git-dir="):
            git_dir = token.split("=", 1)[1]
        elif not token.startswith("-"):
            targets.append(token)
    return targets, git_dir


def _git_init_ok(targets: list[str], git_dir: str | None, binaries: set[str]) -> bool:
    """One target under /tmp/ that is not the gitleaks binary; a git dir only under /tmp/."""
    under_tmp = r"/tmp/[\w.-]*\w"
    return (len(targets) == 1 and bool(re.fullmatch(under_tmp, targets[0]))
            and targets[0] not in binaries
            and (git_dir is None or bool(re.fullmatch(under_tmp, git_dir))))


def build_cache_problems(text: str) -> list[str]:
    """A cached backend build rebuilds its runtime stage (MKC-494).

    The apt layer's cache key is only its `RUN` text and the pinned base, so a build with
    `cache-from` could reuse an old apt upgrade while the scanned image (built fresh) passed.
    """
    found: list[str] = []
    for job in sorted(ci_jobs(text)):
        for step in _steps(_strip_comments(job_text(text, job))):
            if not (BUILD_PUSH.search(step) and BACKEND_CONTEXT.search(step)
                    and re.search(r"^\s*cache-from:", step, re.MULTILINE)):
                continue
            filters = NO_CACHE_FILTERS.search(step)
            stages = {s.strip() for s in filters.group(1).split(",")} if filters else set()
            if "runtime" not in stages:
                found.append(f"{CI.as_posix()}: job '{job}': the backend build-push step with "
                             "cache-from needs 'no-cache-filters: runtime' (the apt upgrade "
                             "is never taken from the cache)")
    return found


def eval_gate_problems(text: str) -> list[str]:
    """The eval gate (MKC-35) always runs, reads the event file and stays off the live path."""
    code = _strip_comments(text)
    found: list[str] = []
    if "github.event.pull_request.body" in code:
        found.append(f"{CI.as_posix()}: reads github.event.pull_request.body; the job "
                     f"'{EVAL_GATE}' reads the PR body from the event file")
    job = _strip_comments(job_text(text, EVAL_GATE))
    if EVAL_GATE not in ci_jobs(text):
        return found
    where = f"{CI.as_posix()}: job '{EVAL_GATE}'"
    # The whole file: a top-level `defaults` or an alias elsewhere can reach the gate job.
    found += [f"{where} (anywhere in the file): {p}" for p in _unread_yaml_problems(text)]
    if re.search(r"^    if:", job, re.MULTILINE):
        found.append(f"{where}: must always run (no job-level 'if:'), it is a required check")
    if any(re.search(r"^      (?:- |  )if:", step, re.MULTILINE) for step in _steps(job)):
        found.append(f"{where}: no step may have an 'if:' (a skipped step would pass the gate)")
    if "continue-on-error" in job:
        found.append(f"{where}: must not set continue-on-error (a failed gate must fail)")
    if re.search(r"^    needs:", job, re.MULTILINE):
        found.append(f"{where}: must have no 'needs:' (a failed job it needs would skip the "
                     "gate, and a skipped job passes a required check)")
    top = TOP_DEFAULTS.search(code + "\n")
    if SHELL_KEY.search(job) or (top and SHELL_KEY.search(top.group(1) + top.group(2))):
        found.append(f"{where}: no 'shell:' override (step, job or workflow 'defaults'): a "
                     "shell without '-e' or 'pipefail' could pass a failed gate")
    found += [f"{where}: {p}" for p in _layout_problems(job)]
    gates = [s for s in _steps(job) if re.search(r"\bmkc eval gate\b", s)]
    if len(gates) != 1 or _run_command(gates[0]) != GATE_COMMAND:
        found.append(f"{where}: exactly one step must run exactly '{GATE_COMMAND}' (on its "
                     "'run:' line or alone in a 'run: |' block; no second command, '||', pipe, "
                     "'set +e', 'if', '!' or '&': nothing may decide the step's exit code)")
    if not re.search(r"\bmkc eval gate\b", job):
        found.append(f"{where}: must run 'mkc eval gate'")
    if "GITHUB_EVENT_PATH" not in job:
        found.append(f"{where}: must pass the event file ('--event \"$GITHUB_EVENT_PATH\"')")
    if not re.search(r"^\s*fetch-depth:\s*0\b", job, re.MULTILINE):
        found.append(f"{where}: needs 'fetch-depth: 0' to diff against the PR's base")
    if re.search(r"--live\b", job):
        found.append(f"{where}: must not run the live path ('--live') until MKC-365 arms it")
    return found


def backend_tests_problems(text: str) -> list[str]:
    """MKC-570, MKC-647: `backend` runs the selected tests, `backend-full` the whole suite
    only when started by hand (`workflow_dispatch`)."""
    found: list[str] = []
    jobs = ci_jobs(text)
    if "backend" in jobs:
        where = f"{CI.as_posix()}: job 'backend'"
        job = _strip_comments(job_text(text, "backend"))
        if "scripts/select_tests.py" not in job:
            found.append(f"{where}: must run the selected tests (scripts/select_tests.py)")
        if re.search(r"^      - run: uv run pytest -v\s*$", job, re.MULTILINE):
            found.append(f"{where}: must not run the whole suite as a step ('uv run pytest -v'); "
                         f"'{BACKEND_FULL}' runs it")
        if not re.search(r"^\s*fetch-depth:\s*0\b", job, re.MULTILINE):
            found.append(f"{where}: needs 'fetch-depth: 0' so select_tests.py can diff against "
                         "origin/main")
        found += _selected_step_problems(job, where)
        found += _skip_env_problems(job, where)
    if BACKEND_FULL in jobs:
        full = _strip_comments(job_text(text, BACKEND_FULL))
        found += _backend_full_problems(full)
        found += _skip_env_problems(full, f"{CI.as_posix()}: job '{BACKEND_FULL}'")
    found += _pull_request_type_problems(_strip_comments(text))
    return found


# MKC-572.6 (the PR #582 review note 2): the `backend` job's selected-tests step, pinned
# exactly, so no `|| true`, `echo` or other `if:` can let a failing test pass.
SELECTED_STEP = "pytest, the selected tests"
SELECTED_IF = "github.event_name == 'pull_request' || github.event_name == 'push'"
# MKC-647: on a push to main, the merged PR's changes (the first parent); on a PR, main.
SELECT_BASE = "${{ github.event_name == 'push' && 'HEAD^1' || 'origin/main' }}"
SELECTED_RUN = "\n".join([
    'sel="$RUNNER_TEMP/selected"',
    'python3 ../scripts/select_tests.py --base "$SELECT_BASE" > "$sel" 2> "$sel.log"'
    ' || echo ALL > "$sel"',
    'cat "$sel.log"',
    "if grep -qx ALL \"$sel\" || ! grep -q '^select_tests: selected ' \"$sel.log\"; then",
    "uv run pytest -v",
    'elif [ -s "$sel" ]; then',
    'uv run pytest -v $(cat "$sel") || [ $? -eq 5 ]',
    "else",
    'echo "no backend tests selected"',
    "fi",
])
# Settings that deselect or skip tests may not appear in `backend` or `backend-full`.
SKIP_ENV = ("PYTEST_ADDOPTS", "MKC_SKIP_DB_TESTS")


def _selected_step_problems(job: str, where: str) -> list[str]:
    found: list[str] = []
    steps = [s for s in _steps(job) if _step_name(s) == SELECTED_STEP]
    if len(steps) != 1:
        return [f"{where}: needs exactly one step '{SELECTED_STEP}'"]
    step = steps[0]
    if _run_command(step) != SELECTED_RUN:
        found.append(f"{where}: step '{SELECTED_STEP}' must run exactly the pinned script "
                     "(no '|| true', no 'echo' in place of a pytest run)")
    conditions = re.findall(r"^        if:[ \t]*(.*?)[ \t]*$", step, re.MULTILINE)
    if conditions != [SELECTED_IF]:
        found.append(f"{where}: step '{SELECTED_STEP}' needs exactly 'if: {SELECTED_IF}'")
    bases = re.findall(r"^          SELECT_BASE:[ \t]*(.*?)[ \t]*$", step, re.MULTILINE)
    if bases != [SELECT_BASE]:  # MKC-647: `HEAD` would select no tests with no error
        found.append(f"{where}: step '{SELECTED_STEP}' needs exactly "
                     f"'SELECT_BASE: {SELECT_BASE}'")
    if "continue-on-error" in job:
        found.append(f"{where}: must not set continue-on-error (a failed test must fail)")
    return found


def _skip_env_problems(job: str, where: str) -> list[str]:
    return [f"{where}: must not set {name} (it deselects or skips tests)"
            for name in SKIP_ENV if re.search(rf"\b{name}\b", job)]


def _backend_full_problems(job: str) -> list[str]:
    where = f"{CI.as_posix()}: job '{BACKEND_FULL}'"
    found: list[str] = []
    match = re.search(r"^    if:[ \t]*(.*?)[ \t]*$", job, re.MULTILINE)
    condition = match.group(1) if match else ""
    wrapped = re.fullmatch(r"\$\{\{\s*(.*?)\s*\}\}", condition)
    if (wrapped.group(1) if wrapped else condition) != BACKEND_FULL_IF:
        found.append(f"{where}: needs exactly 'if: {BACKEND_FULL_IF}' (MKC-647: the whole "
                     "suite only when started by hand, workflow_dispatch)")
    steps = _steps(job)
    if not any(_run_command(s) == "uv run pytest -v" for s in steps):
        found.append(f"{where}: one step must run exactly 'uv run pytest -v' (the whole suite)")
    if not any("MKC_TEST_LANGGRAPH=1" in (_run_command(s) or "") for s in steps):
        found.append(f"{where}: must run tier B (the LangGraph tests, 'MKC_TEST_LANGGRAPH=1')")
    if "select_tests" in job:
        found.append(f"{where}: must not run the selector (select_tests.py): it runs everything")
    if any(re.search(r"^      (?:- |  )if:", step, re.MULTILINE) for step in steps):
        found.append(f"{where}: no step may have an 'if:' (a skipped step would pass the job)")
    if "continue-on-error" in job:
        found.append(f"{where}: must not set continue-on-error (a failed test must fail)")
    return found


def _pull_request_type_problems(code: str) -> list[str]:
    """The `pull_request` trigger keeps GitHub's default types and adds `labeled`."""
    on = re.search(r"^on:[ \t]*\n((?:[ \t]+.*\n|[ \t]*\n)*)", code + "\n", re.MULTILINE)
    trigger = re.search(r"^  pull_request:[ \t]*\n((?:    .*\n|[ \t]*\n)*)",
                        on.group(1) if on else "", re.MULTILINE)
    listed = re.search(r"^    types:\s*\[([^\]]*)\]", trigger.group(1) if trigger else "",
                       re.MULTILINE)
    types = ({t.strip() for t in listed.group(1).split(",")} if listed
             else {"opened", "synchronize", "reopened"})
    missing = [t for t in PR_TYPES if t not in types]
    if not missing:
        return []
    return [f"{CI.as_posix()}: the pull_request trigger must list the types "
            f"[{', '.join(PR_TYPES)}]; missing: {', '.join(missing)}"]


def _publish_needs_problems(text: str) -> list[str]:
    """`publish` must wait for every required job, so a red check never ships an image."""
    job = _strip_comments(job_text(text, PUBLISH_JOB))
    if not job:
        return []
    match = re.search(r"^    needs:\s*\[([^\]]*)\]", job, re.MULTILINE)
    needs = {n.strip() for n in match.group(1).split(",")} if match else set()
    return [f"{CI.as_posix()}: job '{PUBLISH_JOB}' must need '{j}'"
            for j in PUBLISH_NEEDS if j not in needs]


def job_text(text: str, job: str) -> str:
    """The lines of one job, up to the next job at the same indent."""
    pattern = rf"^  {re.escape(job)}:\s*\n((?:    .*\n|\s*\n)*)"
    match = re.search(pattern, text + "\n", re.MULTILINE)
    return match.group(1) if match else ""


if __name__ == "__main__":
    found = problems()
    for p in found:
        print(p)
    sys.exit(1 if found else 0)
