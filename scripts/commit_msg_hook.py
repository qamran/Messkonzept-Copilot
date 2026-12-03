"""A `commit-msg` hook (MKC-246): refuse a message that the pre-PR gate would refuse.

It applies `commit_report.py`'s subject and `Refs:` rules to the message file git passes,
so a typo such as `Refs: qamra/...` never reaches a pushed commit. Git comment lines
(`#`) are ignored; git's own merge messages pass, as the gate skips merge commits.

Installed as a hand-written `/bin/sh` hook in `.git/hooks/commit-msg`, shared by every worktree
(AGENTS.md "Commits"). Never run `pre-commit install --hook-type commit-msg` in a clone: it moves
that hook to `commit-msg.legacy` and every commit fails (decision 131).
Usage: python scripts/commit_msg_hook.py <message file>
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commit_report import REFS, SUBJECT


def problems(message: str) -> list[str]:
    lines = [line for line in message.replace("\r", "").splitlines() if not line.startswith("#")]
    subject = lines[0] if lines else ""
    if subject.startswith("Merge "):
        return []
    found: list[str] = []
    if not SUBJECT.match(subject):
        found.append(f"subject is not 'MKC-<n>: <summary>': {subject!r}")
    refs = [line.strip() for line in lines[1:] if line.strip().startswith("Refs:")]
    if not refs:
        found.append("no 'Refs: qamran/Messkonzept-Copilot#<issue>' line")
    elif len(refs) > 1:
        found.append(f"more than one Refs: line: {refs!r}")
    found += [f"bad trailer: {r!r}" for r in refs if not REFS.match(r)]
    return found


def main(argv: list[str]) -> int:
    found = problems(Path(argv[1]).read_text(encoding="utf-8"))
    for p in found:
        print(f"commit-msg: {p}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
