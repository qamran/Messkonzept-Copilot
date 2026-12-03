"""Check HANDOFF.md and the lane handoff files that agents rely on after a session restart.

- HANDOFF.md (the coordinator's file): its sections and `**Last updated:**`.
- handoff/TEMPLATE.md and every handoff/lane-*.md (MKC-168.2, decision 61): a
  `**Last updated:**` line and the sections In progress, Next steps and Recent log.
  No lane files is valid (no lane running).
- The status doc (MKC-396, decision 142): its ticket sections (a `## ` heading that names
  `MKC-<n>`) carry no temporary state: "in review", "for review", "under review",
  "waiting", "waits", "pending", "awaiting". State lives in HANDOFF.md and the lane files.
  Backticked identifiers (`pending_approval`) are not state.

Usage: python scripts/check_handoff.py  (exit code 0 = ok, 1 = problems)
"""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent

SECTIONS = [
    "## Read this first",
    "## Current state",
    "## Lanes",
    "## In progress",
    "## Next steps",
    "## Blocked / waiting on user",
    "## Recent log",
    "## Key links",
]

LANE_SECTIONS = [
    "## In progress",
    "## Next steps",
    "## Recent log",
]

STATUS = "docs/241120261430-project-status.md"
TICKET_HEADING = re.compile(r"^## .*\bMKC-\d+")
STATE_WORDS = re.compile(
    r"\b(?:in review|for review|under review|waiting|waits|pending|awaiting)\b", re.IGNORECASE
)
CODE = re.compile(r"`[^`]*`")

LAST_UPDATED = re.compile(r"\*\*Last updated:\*\* \d{2}\.\d{2}\.\d{4}, \d{2}:\d{2}")


def _check(path: Path, name: str, sections: list[str]) -> list[str]:
    if not path.is_file():
        return [f"{name}: file missing"]
    text = path.read_text(encoding="utf-8")
    found = [f"{name}: missing section '{s}'" for s in sections if s not in text]
    if not LAST_UPDATED.search(text):
        found.append(f"{name}: missing '**Last updated:** dd.MM.yyyy, HH:mm'")
    return found


def state_problems(root: Path = ROOT) -> list[str]:
    """Temporary state words in the status doc's ticket sections (MKC-396)."""
    path = root / STATUS
    if not path.is_file():
        return [f"{STATUS}: file missing"]
    found: list[str] = []
    in_ticket = False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.startswith("## "):
            in_ticket = TICKET_HEADING.match(line) is not None
            continue
        match = STATE_WORDS.search(CODE.sub("", line)) if in_ticket else None
        if match:
            found.append(
                f"{STATUS}:{number}: temporary state '{match.group(0)}' in a ticket section "
                f"(state goes in HANDOFF.md or the lane file): {line.strip()}"
            )
    return found


def problems(root: Path = ROOT) -> list[str]:
    found = _check(root / "HANDOFF.md", "HANDOFF.md", SECTIONS)
    found += _check(root / "handoff" / "TEMPLATE.md", "handoff/TEMPLATE.md", LANE_SECTIONS)
    for lane in sorted((root / "handoff").glob("lane-*.md")):
        found += _check(lane, f"handoff/{lane.name}", LANE_SECTIONS)
    return found + state_problems(root)


if __name__ == "__main__":
    found = problems()
    for p in found:
        print(p)
    sys.exit(1 if found else 0)
