"""The CI eval gate (MKC-35, feature 50, decisions 55 and 219 to 221).

One `ci` job, `eval-gate`, always runs `mkc eval gate`. The gate decides in this order:

1. **Skip.** It reads the PR's changed files itself (`changed_files`). When no watched path
   changed (`GATE_PATHS`, `GATE_SELF_PATHS`), it skips at EUR 0 and says so.
2. **Not armed.** Until MKC-365 records the baseline (`recorded` is null in
   `eval/gate/baseline.json`), it says "not armed" and passes.
3. **Needs the live gate.** When prompts or models changed, the replay keys miss, so the
   gate needs the live path. In CI the live path is off (no secret enters `ci.yml`): the gate
   says "needs the live gate (MKC-365)" and passes. A replay miss on any other change gives
   the same line (decision 220).
4. **Run.** The scorer (`evaluate`) runs the gate's subset with a client that stops at the
   cost cap (`CappedClient`). A reached cap fails the gate. Then `compare`: a metric that
   dropped by more than its tolerance fails it, and so does a case that passed in the
   baseline and fails now, unless the PR body names it under "Accepted changes" (decision 55).

A push event has no PR to gate (the command passes it, `is_pull_request`). Everything here is
pure apart from `changed_files` (git): the scorer and the client come from the caller.
"""

import json
import re
import subprocess
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

GATE_PATHS: Mapping[str, tuple[str, ...]] = {
    "prompts": ("backend/prompts/",),
    "models": ("backend/src/mkc/models/",),
    "extraction": ("backend/src/mkc/extraction/", "backend/src/mkc/harness/"),
    "rules": (
        "backend/src/mkc/advisor/",
        "backend/data/rules.yaml",
        "backend/data/lbs_structures.yaml",
    ),
    "retrieval": ("backend/src/mkc/rag/",),
}
"""Area -> repo-relative prefixes; a directory ends with `/`. The only list of them."""

GATE_SELF_PATHS: tuple[str, ...] = ("backend/src/mkc/eval/", "eval/gate/")
"""The gate's own scorers, baseline and subset (ruling H12): a change runs the gate, area
`gate`, on replay."""

LIVE_AREAS = frozenset({"prompts", "models"})
"""A change here changes the model requests, so the recorded replies miss."""

BASELINE_FILE = Path(__file__).resolve().parents[4] / "eval" / "gate" / "baseline.json"
NEEDS_LIVE = "needs the live gate (MKC-365)"
ACCEPTED_HEADING = re.compile(r"^#{1,6}\s+accepted changes\s*#*\s*$", re.IGNORECASE)
HEADING = re.compile(r"^#{1,6}\s")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(\S+)")


# --- which files changed -------------------------------------------------------------


@dataclass(frozen=True)
class Changes:
    areas: set[str]
    run: bool
    needs_live: bool


def _matches(path: str, prefix: str) -> bool:
    return path.startswith(prefix) if prefix.endswith("/") else path == prefix


def classify(changed: Iterable[str]) -> Changes:
    """The watched areas `changed` touches; prompts or models need the live path."""
    areas: set[str] = set()
    for path in changed:
        for area, prefixes in GATE_PATHS.items():
            if any(_matches(path, p) for p in prefixes):
                areas.add(area)
        if any(_matches(path, p) for p in GATE_SELF_PATHS):
            areas.add("gate")
    return Changes(areas=areas, run=bool(areas), needs_live=bool(areas & LIVE_AREAS))


def changed_files(base: str, *, cwd: Path) -> list[str]:
    """The files the checked-out HEAD changed since its merge base with `base` (three dots).
    `--no-renames`: a rename is a deletion and an addition, so both names count."""
    done = subprocess.run(
        ["git", "-C", str(cwd), "diff", "--no-renames", "--name-only", "-z", f"{base}...HEAD"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return [name for name in done.stdout.split("\0") if name]


# --- the baseline and the comparison -------------------------------------------------


@dataclass(frozen=True)
class Baseline:
    suite: str
    recorded: str | None
    metrics: dict[str, float]
    tolerance: dict[str, float]
    cases: list[dict[str, Any]]

    @property
    def armed(self) -> bool:
        """A recorded baseline arms the gate (MKC-365 records it)."""
        return self.recorded is not None


def load_baseline(path: Path = BASELINE_FILE) -> Baseline:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Baseline(
        suite=str(data["suite"]),
        recorded=data.get("recorded"),
        metrics={str(k): float(v) for k, v in data.get("metrics", {}).items()},
        tolerance={str(k): float(v) for k, v in data.get("tolerance", {}).items()},
        cases=[dict(c) for c in data.get("cases", [])],
    )


@dataclass(frozen=True)
class Verdict:
    passed: bool
    dropped: list[str]
    regressed: list[str]
    accepted: list[str]
    lines: list[str]


def compare(baseline: Baseline, current: Mapping[str, Any], *, accepted: set[str]) -> Verdict:
    """`current` (a report: `metrics`, `cases`) against the baseline. A metric or a passing
    case that `current` lacks counts as a drop or a regression."""
    metrics = current.get("metrics") or {}
    now_cases = {str(c["key"]): bool(c["passed"]) for c in current.get("cases") or []}
    dropped: list[str] = []
    lines: list[str] = []
    for name, before in baseline.metrics.items():
        tolerance = baseline.tolerance.get(name, 0.0)
        now = metrics.get(name)
        if now is None:
            dropped.append(name)
            lines.append(f"eval gate: metric {name} is missing from the report (was {before})")
        elif before - float(now) > tolerance:
            dropped.append(name)
            lines.append(
                f"eval gate: metric {name} dropped from {before} to {now}, "
                f"beyond its tolerance of {tolerance}"
            )
    regressed: list[str] = []
    accepted_now: list[str] = []
    for case in baseline.cases:
        key = str(case["key"])
        if not case.get("passed") or now_cases.get(key) is True:
            continue
        if key in accepted:
            accepted_now.append(key)
            lines.append(f"eval gate: case {key} passed before and fails now (accepted in the PR)")
        else:
            regressed.append(key)
            how = "is missing now" if key not in now_cases else "fails now"
            lines.append(f"eval gate: case {key} passed in the baseline and {how}")
    passed = not dropped and not regressed
    return Verdict(passed, dropped, regressed, accepted_now, lines)


# --- the PR body ---------------------------------------------------------------------


def accepted_changes(body: str | None) -> set[str]:
    """The keys listed under a heading "Accepted changes", up to the next heading: each list
    item's first word, backticks removed."""
    keys: set[str] = set()
    inside = False
    for line in (body or "").splitlines():
        if HEADING.match(line):
            inside = bool(ACCEPTED_HEADING.match(line.strip()))
            continue
        item = LIST_ITEM.match(line) if inside else None
        if item:
            key = item.group(1).strip("`")
            if key:
                keys.add(key)
    return keys


def _event(event_path: Path | None) -> dict[str, Any]:
    if event_path is None:
        return {}
    data = json.loads(event_path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def is_pull_request(event_path: Path | None) -> bool:
    """The GitHub event file names a pull request (a push event does not)."""
    return isinstance(_event(event_path).get("pull_request"), dict)


def pr_body(event_path: Path | None) -> str | None:
    """`pull_request.body` of the GitHub event file (no secret needed); None for a push event
    or no file."""
    pr = _event(event_path).get("pull_request")
    body = pr.get("body") if isinstance(pr, dict) else None
    return body if isinstance(body, str) else None
