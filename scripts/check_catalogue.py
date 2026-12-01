"""Check the MKC-30 user task: Berlin fully extracted and approved once, end to end, with
its counts in the status doc (success criterion 2).

The status doc's section whose `## ` heading starts with `## Commit and catalogue (MKC-30)`
must hold the line

    - **Berlin end to end:** <I> items, <C> committed, <R> rejected, <F> failed

with whole numbers, I at least 1, C at least 1, and C + R + F = I (every item settled, so
the run is `done`). More text may follow. Red until the user's approval pass.

Usage: python scripts/check_catalogue.py  (exit code 0 = ok, 1 = problems)
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUS = Path("docs/241120261430-project-status.md")
HEADING = "## Commit and catalogue (MKC-30)"
LINE = "- **Berlin end to end:** <I> items, <C> committed, <R> rejected, <F> failed"
PATTERN = re.compile(
    r"^- \*\*Berlin end to end:\*\* (\d+) items, (\d+) committed, (\d+) rejected, (\d+) failed"
    r"(?:\W|$)"
)


def _section(text: str) -> list[str] | None:
    """The lines of the MKC-30 section, or None."""
    lines = text.splitlines()
    for start, line in enumerate(lines):
        if line.startswith(HEADING):
            body = []
            for following in lines[start + 1 :]:
                if following.startswith("## "):
                    break
                body.append(following)
            return body
    return None


def _settled(match: re.Match[str]) -> bool:
    items, committed, rejected, failed = (int(g) for g in match.groups())
    return items >= 1 and committed >= 1 and committed + rejected + failed == items


def problems(root: Path = ROOT) -> list[str]:
    path = root / STATUS
    if not path.is_file():
        return [f"{STATUS}: file missing"]
    body = _section(path.read_text(encoding="utf-8"))
    if body is None:
        return [f"{STATUS}: no '{HEADING}' section"]
    for line in body:
        match = PATTERN.match(line)
        if match and _settled(match):
            return []
    return [f"{STATUS}: the MKC-30 section needs '{LINE}' (I >= 1, C >= 1, C + R + F = I)"]


if __name__ == "__main__":
    found = problems()
    for p in found:
        print(p)
    sys.exit(1 if found else 0)
