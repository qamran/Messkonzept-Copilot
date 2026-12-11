"""The CI eval gate (MKC-35, feature 50, decisions 55 and 219 to 221).

One `ci` job, `eval-gate`, always runs `mkc eval gate`. The gate decides in this order:

1. **Skip.** It reads the PR's changed files itself (`changed_files`). When no watched path
   changed (`GATE_PATHS`, `GATE_SELF_PATHS`), it skips at EUR 0 and says so.
2. **Not armed.** A baseline with `recorded` null says "not armed" and passes. MKC-365 armed
   the repo's baseline (run 30's recordings, decision 330), so only an old branch sees this.
3. **Run.** The scorer (`evaluate`) runs the gate's subset with a client that stops at the
   cost cap (`CappedClient`), on replay unless `--live` and prompts or models changed (CI
   never passes `--live`). A reached cap fails the gate. A reply missing on replay fails it
   with one line (`MISS_LINE`, PR #518 note 1): a prompt or model change needs its own
   recordings, made by hand as an eval Job in production and committed in its PR. Then
   `compare`: a metric that dropped by more than its tolerance fails it, and so does a case
   that passed in the baseline and fails now, unless the PR body names it under "Accepted
   changes" (decision 55).

The baseline is read from the PR's base ref (`baseline_from_base`, PR #518 note 2), so a PR
can't lower its own bar. The base's first armed baseline comes from the head once, and the
gate says so (ruling B8 (7)).

A push event has no PR to gate (the command passes it, `is_pull_request`). Everything here is
pure apart from `changed_files` (git): the scorer and the client come from the caller.
"""

import json
import re
import subprocess
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mkc.eval.paths import eval_path
from mkc.models.types import ModelError, ModelReply, ReplayMiss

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

BASELINE_FILE = eval_path("gate", "baseline.json")  # MKC-626: MKC_EVAL_DIR
GOLD_FILE = eval_path("gate", "gold.json")
"""The verified gold of the subset (facts and page references only, MKC-365)."""
RECORDINGS_DIR = eval_path("gate", "recordings")
"""The recorded replies of the subset's run (MKC-365); the replay default of the gate."""
BASELINE_IN_REPO = "eval/gate/baseline.json"
"""The baseline's repo-relative path, read at the base ref with git."""
MISS_LINE = "record the gate subset again in production and commit the recordings"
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
    return _baseline(json.loads(path.read_text(encoding="utf-8")))


def _baseline(data: Mapping[str, Any]) -> Baseline:
    return Baseline(
        suite=str(data["suite"]),
        recorded=data.get("recorded"),
        metrics={str(k): float(v) for k, v in data.get("metrics", {}).items()},
        tolerance={str(k): float(v) for k, v in data.get("tolerance", {}).items()},
        cases=[dict(c) for c in data.get("cases", [])],
    )


def baseline_from_base(base: str, *, cwd: Path, head: Path) -> tuple[Baseline, list[str]]:
    """The baseline at the base ref (PR #518 note 2). When the base has no recorded one (or
    no file) and `head` has, the head's is used once and a line says so (ruling B8 (7)).
    A base ref git does not know is a `ValueError`."""

    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(cwd), *args], capture_output=True, text=True, encoding="utf-8"
        )

    if git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode != 0:
        raise ValueError(f"the base ref {base} is not known to git")
    shown = git("show", f"{base}:{BASELINE_IN_REPO}")
    at_base = _baseline(json.loads(shown.stdout)) if shown.returncode == 0 else None
    if at_base is not None and at_base.armed:
        return at_base, []
    at_head = load_baseline(head)
    if at_head.armed:
        return at_head, [
            f"eval gate: first armed baseline: read from the head (the base ref {base} has "
            "none recorded)"
        ]
    return at_base or at_head, []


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


# --- the cost cap --------------------------------------------------------------------


class CostCapReached(ModelError):
    """The gate's spend reached `--max-eur`: no further call starts. A `ModelError`, not a
    transient one, so nothing retries it."""


class CappedClient:
    """The model client the gate hands to the scorer. No call starts once the spend has
    reached `max_eur`. It remembers a replay miss and a reached cap, so the gate decides on
    them even when the scorer (or the harness inside it) swallows the error, and the
    `prompt_version` each call sent, so the gate's report names them (MKC-595.14)."""

    METHODS = ("chat", "chat_with_tools", "vision", "chat_structured")

    def __init__(self, client: Any, *, max_eur: float) -> None:
        self._client = client
        self.max_eur = max_eur
        self.spend_eur = 0.0
        self.capped = False
        self.missed = False
        self.prompt_versions: set[str] = set()

    def __getattr__(self, name: str) -> Any:
        target = getattr(self._client, name)
        if name not in self.METHODS:
            return target

        def call(*args: Any, **kwargs: Any) -> ModelReply:
            if self.spend_eur >= self.max_eur:
                self.capped = True
                raise CostCapReached(
                    f"the gate's cost cap of EUR {self.max_eur} (--max-eur) is reached"
                )
            if kwargs.get("prompt_version"):
                self.prompt_versions.add(str(kwargs["prompt_version"]))
            try:
                reply: ModelReply = target(*args, **kwargs)
            except ReplayMiss:
                self.missed = True
                raise
            self.spend_eur += float(reply.usage.cost_eur)
            return reply

        return call


# --- the gate ------------------------------------------------------------------------

Evaluate = Callable[[Any], Mapping[str, Any]]
ClientFor = Callable[[str], Any]


@dataclass(frozen=True)
class GateResult:
    passed: bool
    ran: bool
    mode: str | None
    spend_eur: float
    lines: list[str] = field(default_factory=list)


def _named(areas: Iterable[str]) -> str:
    return ", ".join(sorted(areas))


def run_gate(
    changed: Sequence[str],
    *,
    baseline: Baseline,
    evaluate: Evaluate,
    client_for: ClientFor,
    live: bool,
    max_eur: float,
    pr_body: str | None,
) -> GateResult:
    """Skip, "not armed", or run the subset (a replay miss fails) and compare."""
    changes = classify(changed)
    if not changes.run:
        return GateResult(
            True, False, None, 0.0,
            ["eval gate: skipped: no prompt, model, extraction, rules, retrieval or gate file "
             "changed (EUR 0)"],
        )  # fmt: skip
    areas = _named(changes.areas)
    if not baseline.armed:
        return GateResult(
            True, False, None, 0.0,
            [f"eval gate: changed areas: {areas}; the gate is not armed: no recorded baseline "
             "yet (MKC-365 records it); passed"],
        )  # fmt: skip
    mode = "live" if changes.needs_live and live else "replay"
    client = CappedClient(client_for(mode), max_eur=max_eur)
    report: Mapping[str, Any] | None = None
    with suppress(CostCapReached, ReplayMiss):  # the client remembers which
        report = evaluate(client)
    spend = client.spend_eur
    if client.capped:
        return GateResult(
            False, True, mode, spend,
            [f"eval gate: the cost cap of EUR {max_eur} (--max-eur) stopped the {mode} run "
             f"after EUR {spend:.4f}; failed"],
        )  # fmt: skip
    if client.missed or report is None:
        return GateResult(
            False, True, mode, spend,
            [f"eval gate: changed areas: {areas}; a recorded reply is missing on {mode}: "
             f"{MISS_LINE}; failed"],
        )  # fmt: skip
    verdict = compare(baseline, report, accepted=accepted_changes(pr_body))
    outcome = "passed" if verdict.passed else "failed"
    head = (
        f"eval gate: changed areas: {areas}; {baseline.suite} on {mode}, EUR {spend:.4f}: {outcome}"
    )
    return GateResult(verdict.passed, True, mode, spend, [head, *verdict.lines])
