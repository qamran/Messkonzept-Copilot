"""Catch a stale PR body and a stale restart file before review (MKC-309.1, decision 114).

Run by scripts/pre_pr.sh (with the gate log and the PR body), by hand on a draft body or
an open PR, and by CI's `docs` job as `python3 scripts/pr_docs_report.py --base origin/main`
(MKC-305: no body, no gate summary, no `gh`; on the PR's merge ref HEAD is detached, so
the branch name gives no ticket key and the key checks drop out). Named outside
`scripts/check_*.py`: CI runs every `check_*.py` with no arguments.

Checks, for the non-merge commits in BASE..HEAD:

- **PR body** (from `--body FILE`, else `--pr N` through `gh`; skipped with a note when
  neither is given, so the gate never fails on an open PR's body that is stale only
  because the new gate output is not in it yet: update the body, then `--pr N`; with
  `--pr N`, a body `gh` can't read is a failure, never a skip, MKC-334.1):
  - it names the head commit and every non-merge commit of the branch (7-character sha);
  - every pytest summary line in it (`=== 2420 passed, 5 skipped ... in 225.42s ===`)
    carries the counts of the gate run on the head (the summary file `pre_pr.sh` writes);
  - MKC-570: when the gate ran only the selected tests, its log has the selector's line
    (`select_tests: selected <n> test modules: <reason>`); the summary keeps it as
    `select`, and the body must carry it as printed (the mark). With 0 selected the gate
    has no pytest line, and the body needs none;
  - MKC-570 (rulings G-570-4, G-570-14): when HEAD is the coordinator's merge of `main`
    (exactly two parents: the branch's last non-merge commit, then an ancestor of BASE),
    the body may name its first parent as the head, and a gate summary of it counts.
- **Restart file** (`handoff/lane-*.md` the branch changed, else `HANDOFF.md`), when the
  branch changed a non-Markdown file:
  - the last commit that changed it is not older than the last commit that changed a
    non-Markdown file; a commit that touches only `uv.lock` or migrations is exempt (the
    coordinator's `uv lock` and migration re-chain on a lane branch; all or nothing, so a
    re-chain commit touches only those files, decision 131);
  - it names the ticket (`MKC-<n>` from the branch `mkc-<n>-<slug>`) as a whole word
    (`MKC-30` is not named by `MKC-309`, but `MKC-30.1` names it; MKC-334.2). It need not
    name the PR: MKC-396 (decision 142) dropped the PR-naming commit.
- **"Last updated" lines** (MKC-334.3, decision 131), on every branch: each Markdown file
  the branch changed that has a `**Last updated:** dd.MM.yyyy, HH:mm` line carries a time
  no older than the last branch commit that changed it, less 10 minutes.
- **Written times** (MKC-305, decision 132), on every branch: in `HANDOFF.md`,
  `handoff/lane-*.md` and the status doc (not `handoff/TEMPLATE.md`), each
  `**Last updated:**` line and `- **dd.MM.yyyy HH:MM**` log entry, as it stands at the
  head, is no later than the committer time (its own offset, minute precision) of the
  branch commit that last wrote it (`git blame`). A line from `main` is not checked; a
  later commit that corrects a late line clears it.
- **One writer for the status doc** (MKC-396, decision 142), on every branch: a branch
  whose non-merge commits change a `handoff/lane-*.md` file (a lane PR) and the status
  doc fails; the coordinator writes the status doc. Lines a merge of `main` brings in are
  not the branch's own.
- **Ticket docs**, when the branch changed a non-Markdown file: a warning when the
  backlog or, on a branch without a lane file, the status doc gains no line naming
  `MKC-<n>` (MKC-396: the coordinator's PR adds a lane ticket's status doc line).
- **A carried pytest line** (MKC-396): a docs-only gate writes "pytest carried forward
  from the green gate at <sha>" into its log; the summary keeps that head as
  `carried_from`, and the report prints it.

Usage:
  python scripts/pr_docs_report.py [--base BASE] [--body FILE | --pr N]
                                   [--gate-log LOG] [--summary FILE]
  --gate-log LOG  read the pytest counts from the gate's log and write the summary first
Exit code 0 = ok, 1 = problems.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

STATUS = "docs/241120261430-project-status.md"
BACKLOG = "docs/superpowers/plans/241120261500-ticket-backlog.md"
PYTEST = re.compile(r"^=+ (\d+ (?:passed|failed|error).*?) in [\d.]+s(?: \([\d:]+\))? =+\s*$")
BRANCH = re.compile(r"^mkc-(\d+)-")
STAMP = re.compile(r"^\*\*Last updated:\*\* (\d{2}\.\d{2}\.\d{4}, \d{2}:\d{2})", re.MULTILINE)
STAMP_SLACK = timedelta(minutes=10)  # decision 131: `date`, then the commit
LOG_ENTRY = re.compile(r"^- \*\*(\d{2}\.\d{2}\.\d{4} \d{2}:\d{2})\*\*")
CARRIED = re.compile(r"^pytest carried forward from the green gate at ([0-9a-f]{7,40})\s*$", re.M)
# MKC-570: the selector's summary line, the mark of a gate that ran only the selected tests.
SELECTED = re.compile(r"^select_tests: selected (\d+) test modules?\b.*$", re.M)
LANE_FILE = re.compile(r"handoff/lane-[\w-]+\.md")


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], capture_output=True, text=True, check=True)
    return done.stdout


def default_summary() -> Path:
    log = os.environ.get("PRE_PR_LOG")
    if log:
        return Path(log).with_name("summary.json")
    return Path(git("rev-parse", "--show-toplevel").strip()) / ".cache" / "pre_pr" / "summary.json"


def pytest_counts(text: str) -> list[str]:
    return [m.group(1) for line in text.splitlines() if (m := PYTEST.match(line.strip()))]


def write_summary(log: Path, summary: Path) -> None:
    text = log.read_text(encoding="utf-8", errors="replace")
    counts = pytest_counts(text)
    head = git("rev-parse", "HEAD").strip()
    summary.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, str | None] = {"head": head, "pytest": counts[-1] if counts else None}
    carried = CARRIED.search(text)
    note = ""
    if carried:  # MKC-396: a docs-only gate carries the last green gate's line forward
        data["carried_from"] = carried.group(1)
        note = f" (carried from {carried.group(1)[:7]}, docs only since)"
    marks = [m.group(0).strip() for m in SELECTED.finditer(text.replace("\r", ""))]
    if marks:  # MKC-570: a selected run; the body carries the selector's line as the mark
        data["select"] = marks[-1]
        note += f"; {marks[-1]}"
    summary.write_text(json.dumps(data), encoding="utf-8")
    print(f"gate summary: head {head[:7]}, pytest {data['pytest']}{note}")


def commits(base: str) -> list[tuple[str, list[str]]]:
    """(sha, files) of the non-merge commits in base..HEAD, oldest first."""
    out = git("log", "--no-merges", "--reverse", "--format=@%H", "--name-only", f"{base}..HEAD")
    result: list[tuple[str, list[str]]] = []
    for line in out.splitlines():
        if line.startswith("@"):
            result.append((line[1:], []))
        elif line.strip() and result:
            result[-1][1].append(line.strip())
    return result


def names(word: str, text: str) -> bool:
    """`word` as a whole word: `MKC-30` is not named by `MKC-309` nor `PR #7` by `PR #70`,
    but a sub-issue key `MKC-30.1` names `MKC-30` (MKC-334.2, decision 131)."""
    return re.search(rf"(?<![\w-]){re.escape(word)}(?!\d)", text) is not None


def is_code(path: str) -> bool:
    return not path.endswith(".md")


def exempt(files: list[str]) -> bool:
    """The coordinator's commits on a lane branch: only uv.lock or migrations."""
    return all(f.endswith("uv.lock") or "/migrations/" in f for f in files)


def open_pr_body(pr: int) -> tuple[str | None, str | None]:
    """(body, None), or (None, why) when `gh` could not read PR #pr (MKC-334.1)."""
    gh = shutil.which("gh")  # finds gh.exe or gh.cmd on Windows too
    if gh is None:
        return None, f"PR body: --pr {pr} given, but gh is not installed (no PR body read)"
    args = [gh, "pr", "view", str(pr), "--json", "number,body"]
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as err:
        return None, f"PR body: gh could not read PR #{pr} ({type(err).__name__})"
    if done.returncode != 0:
        why = (done.stderr.strip().splitlines() or [f"exit {done.returncode}"])[-1]
        return None, f"PR body: gh could not read PR #{pr} ({why})"
    try:
        body = json.loads(done.stdout)["body"]
    except (ValueError, KeyError, TypeError):
        return None, f"PR body: gh gave no JSON body for PR #{pr}"
    if not isinstance(body, str):
        return None, f"PR body: gh gave no JSON body for PR #{pr}"
    return body, None


def heads(shas: list[str], base: str) -> list[str]:
    """HEAD, and (MKC-570, rulings G-570-4 and G-570-14) when HEAD is the coordinator's merge
    of `main` its first parent too: the body and the gate summary may name it. That merge has
    exactly two parents, the first the branch's last non-merge commit and the second an
    ancestor of BASE (a side branch or an octopus merge brings in commits no gate saw)."""
    head, *parents = git("rev-list", "--parents", "-n", "1", "HEAD").split()
    if len(parents) != 2 or not shas or parents[0] != shas[-1]:
        return [head]
    on_base = subprocess.run(
        ["git", "merge-base", "--is-ancestor", parents[1], base], capture_output=True
    )
    return [head, parents[0]] if on_base.returncode == 0 else [head]


def body_problems(
    body: str, shas: list[str], summary: Path, base: str = "origin/main"
) -> list[str]:
    found: list[str] = []
    named = heads(shas, base)
    head = named[0]
    if not any(h[:7] in body for h in named):
        also = f" (or the last branch commit {named[1][:7]})" if len(named) > 1 else ""
        found.append(f"PR body: does not name the head commit {head[:7]}{also}")
    found += [f"PR body: does not list the branch commit {s[:7]}" for s in shas if s[:7] not in body]
    lines = pytest_counts(body)
    try:
        data = json.loads(summary.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    mark = data.get("select")
    if data.get("head") not in named:
        found.append(f"no gate summary for the head {head[:7]}: run bash scripts/pre_pr.sh")
        return found
    if mark and mark not in body:
        found.append(f"PR body: the gate ran the selected tests; carry its line '{mark}' "
                     "(select_tests: the mark of a selected run)")
    none_selected = bool(mark) and re.match(r"select_tests: selected 0 test", mark) is not None
    if not lines and not (none_selected and data.get("pytest") is None):
        found.append("PR body: no pytest summary line (copy it from the gate's output)")
    else:
        found += [
            f"PR body: pytest line '{c}' is stale; the gate on the head says '{data['pytest']}'"
            for c in lines
            if c != data["pytest"]
        ]
    return found


def added_lines(base: str, path: str) -> str:
    diff = git("diff", f"{base}...HEAD", "--", path)
    return "\n".join(l for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))


def status_writer_problems(history: list[tuple[str, list[str]]]) -> list[str]:
    """MKC-396 (decision 142): a lane PR touches no status-doc line; the coordinator
    writes the status doc. Only the branch's non-merge commits count."""
    touched = {f for _, files in history for f in files}
    lanes = sorted(f for f in touched if LANE_FILE.fullmatch(f))
    if lanes and STATUS in touched:
        return [
            f"status doc: {STATUS} changed on a lane branch ({', '.join(lanes)}); "
            "lanes never edit the status doc, the coordinator writes it"
        ]
    return []


def restart_problems(base: str, history: list[tuple[str, list[str]]]) -> list[str]:
    code = [i for i, (_, files) in enumerate(history) if any(map(is_code, files)) and not exempt(files)]
    if not code:
        return []
    found: list[str] = []
    touched = {f for _, files in history for f in files}
    lanes = sorted(f for f in touched if LANE_FILE.fullmatch(f))
    candidates = lanes or (["HANDOFF.md"] if "HANDOFF.md" in touched else [])
    branch = git("rev-parse", "--abbrev-ref", "HEAD").strip()
    match = BRANCH.match(branch)
    key = f"MKC-{match.group(1)}" if match else None
    if not candidates:
        found.append("restart file: the branch changed code but no handoff/lane-*.md or HANDOFF.md")
    for path in candidates:
        last = max(i for i, (_, files) in enumerate(history) if path in files)
        if last < code[-1]:
            sha = history[code[-1]][0][:7]
            found.append(f"restart file: {path} was not updated after the code change in {sha}")
        text = Path(git("rev-parse", "--show-toplevel").strip(), path).read_text(encoding="utf-8")
        if key and not names(key, text):
            found.append(f"restart file: {path} does not name {key}")
    if key:
        docs = [(BACKLOG, "check its section")]
        if not lanes:  # a lane branch never writes the status doc
            docs.insert(0, (STATUS, "add it in the coordinator's PR"))
        for doc, who in docs:
            if not names(key, added_lines(base, doc)):
                print(f"warning: {doc} gains no line naming {key}; {who}")
    return found


def stamp_problems(base: str, history: list[tuple[str, list[str]]]) -> list[str]:
    """A `**Last updated:**` line older than the last branch commit that changed its file,
    less STAMP_SLACK, is stale (MKC-334.3). Every Markdown file the branch's non-merge
    commits changed, on code and docs-only branches alike; the commit's own wall-clock
    time, as the line is local time taken with `date`."""
    last: dict[str, str] = {}
    for sha, files in history:
        last.update((f, sha) for f in files if f.endswith(".md"))
    root = Path(git("rev-parse", "--show-toplevel").strip())
    found: list[str] = []
    for path, sha in sorted(last.items()):
        file = root / path
        match = STAMP.search(file.read_text(encoding="utf-8")) if file.is_file() else None
        if not match:
            continue
        stamp = datetime.strptime(match.group(1), "%d.%m.%Y, %H:%M")
        when = datetime.fromisoformat(git("log", "-1", "--format=%cI", sha).strip())
        when = when.replace(tzinfo=None)
        if stamp < when - STAMP_SLACK:
            found.append(
                f"Last updated: {path} says {match.group(1)}, but {sha[:7]} changed it at "
                f"{when:%d.%m.%Y, %H:%M}; take the time with `date` and update the line"
            )
    return found + late_problems(base, history)


def is_logged(path: str) -> bool:
    """The files whose written times the late check covers (MKC-305; not the template)."""
    return path in ("HANDOFF.md", STATUS) or re.fullmatch(r"handoff/lane-[\w-]+\.md", path) is not None


def blamed_lines(base: str, path: str) -> list[tuple[str, int, str]]:
    """(sha, line number, text) of each line of `path` at HEAD that a commit in base..HEAD
    wrote; older lines are blamed on the boundary and left out."""
    out = subprocess.run(
        ["git", "blame", "--line-porcelain", f"{base}..HEAD", "--", path],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    ).stdout
    lines: list[tuple[str, int, str]] = []
    sha, number, boundary = "", 0, False
    for line in out.splitlines():
        if line.startswith("\t"):
            if not boundary:
                lines.append((sha, number, line[1:]))
            sha, boundary = "", False
        elif not sha:
            parts = line.split()
            sha, number = parts[0], int(parts[2])
        elif line == "boundary":
            boundary = True
    return lines


def late_problems(base: str, history: list[tuple[str, list[str]]]) -> list[str]:
    """A `**Last updated:**` line or a `- **dd.MM.yyyy HH:MM**` log entry later than the
    committer time (its own offset, minute precision) of the branch commit that last wrote
    it (MKC-305, decision 132). Each line as it stands at the head, so a later commit that
    corrects a late line clears it; lines from `main` are not checked."""
    branch = {sha for sha, _ in history}
    paths = sorted({f for _, files in history for f in files if is_logged(f)})
    root = Path(git("rev-parse", "--show-toplevel").strip())
    found: list[str] = []
    for path in paths:
        if not (root / path).is_file():
            continue
        for sha, number, text in blamed_lines(base, (root / path).as_posix()):
            match = STAMP.match(text) or LOG_ENTRY.match(text)
            if sha not in branch or not match:
                continue
            written = match.group(1)
            fmt = "%d.%m.%Y, %H:%M" if "," in written else "%d.%m.%Y %H:%M"
            when = datetime.fromisoformat(git("log", "-1", "--format=%cI", sha).strip())
            when = when.replace(tzinfo=None, second=0, microsecond=0)
            if datetime.strptime(written, fmt) > when:
                found.append(
                    f"Written time: {path}:{number} says {written}, but {sha[:7]} committed it "
                    f"at {when:%d.%m.%Y %H:%M}; take the time with `date` just before the commit"
                )
    return found


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--body", type=Path)
    parser.add_argument("--pr", type=int)
    parser.add_argument("--gate-log", type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args(argv)
    summary = args.summary or default_summary()
    if args.gate_log:
        write_summary(args.gate_log, summary)

    history = commits(args.base)
    pr = args.pr
    body: str | None = None
    if args.body:
        body = args.body.read_text(encoding="utf-8")
    found: list[str] = []
    if body is None and pr:
        body, why = open_pr_body(pr)
        found += [why] if why else []
    if body is not None:
        found += body_problems(body, [sha for sha, _ in history], summary, args.base)
    elif not pr:
        print("no PR body (no --body, no --pr): body checks skipped")
    found += status_writer_problems(history)
    found += restart_problems(args.base, history)
    found += stamp_problems(args.base, history)
    print(f"{len(history)} commits in {args.base}..HEAD (merges skipped)")
    for p in found:
        print(f"FAILED: {p}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
