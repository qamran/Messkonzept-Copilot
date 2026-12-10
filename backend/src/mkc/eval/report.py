"""Versioned eval reports and the per-case diff (MKC-31.5, design 11.5, decision 55).

A report is written twice: `<ddMMyyyyHHmmss>-<suite>.json` (the data) and `.md` (for people),
local time, into `REPORTS_DIR` (the repo's `eval/reports/`) unless told otherwise. A `-2`,
`-3` ... goes before the suite when that stem is taken, so two reports never overwrite each
other (MKC-436, decision 171); reports written before keep their minute names. No file is
ever overwritten (MKC-457, decision 175): each file is written in full to a temporary name in
the same folder (never a report name, never `*.json`), then linked into place with `os.link`,
which fails when the name is taken, even by a process that took it after the check. The
`.json` is placed last, so a reader that looks only for `*.json` never sees a report that is
later removed: when a name of a stem is taken, the files placed there (never the `.json`)
are removed and the report moves to the next suffix. The temporaries are removed in every
case (MKC-487, decision 205).

MKC-508 (decisions 258 and 259): a placed file whose removal is refused (a reader holds it
open on Windows) is tried again a few times, then left and named in a WARNING log record; the
report still moves on and is never lost. Once our `.json` is placed the report is complete,
so an interrupt removes none of its files. A temporary of the same suite and ending older than
`STALE_TEMP_SECONDS` (left by a hard kill) is removed on the next write of that suite.

MKC-537 (decision 268): an interrupt inside a file's own `os.link`, after the link is made
and before the report is complete, removes that file too when it is ours (`os.path.samefile`
with its temporary), so no orphan `.md` is left; another process's file stays.

Each report names its model ids, prompt versions, spend in EUR and set sizes, and holds pass
or fail per case, so `regressions` can list the cases that passed before and fail now.
"""

import json
import logging
import os
import re
import time
from collections.abc import Iterator, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from mkc.eval.paths import eval_path

REPORTS_DIR = eval_path("reports")  # MKC-626: MKC_EVAL_DIR, in the image too

STALE_TEMP_SECONDS = 60 * 60
"""A temporary of the suite older than this is a hard kill's leftover (decision 259): no
writer keeps one that long, since the files are rendered before the first is made."""

REMOVE_TRIES = 3
"""How often a placed file is tried before it is left (decision 258)."""

REMOVE_PAUSE_SECONDS = 0.2
"""The pause between two tries."""

log = logging.getLogger(__name__)


ReportFile = tuple[str, str, str | None]
"""One file of a report: its ending after the stem (`.json`, `-chart.csv`), its text, and the
`newline` that `open` gets (None: the platform's, as `write_text`)."""


def write_report(report: Mapping[str, Any], out_dir: Path, *, now: datetime) -> tuple[Path, Path]:
    """Write the JSON and Markdown report into `out_dir` (created) and return both paths."""
    files = report_files(report, now=now)
    json_path, md_path = write_files(out_dir, report["suite"], files, now=now)
    return json_path, md_path


def report_files(report: Mapping[str, Any], *, now: datetime) -> list[ReportFile]:
    """The JSON and the Markdown of `report`, rendered before any file is made."""
    text = json.dumps(report, ensure_ascii=False, indent=2)
    return [(".json", text + "\n", None), (".md", markdown(report, now=now), None)]


def write_files(
    out_dir: Path, suite: str, files: Sequence[ReportFile], *, now: datetime
) -> list[Path]:
    """Place every file of `files` on the first `<ddMMyyyyHHmmss>[-<n>]-<suite>` stem where all
    of their names are free, and return their paths in order. Each file is written to a
    temporary name first and linked into place, the `.json` last; a name taken on a stem
    removes the files placed there and moves on. The temporaries go in every case; the suite's
    stale ones, left by a hard kill, go first."""
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_stale(out_dir, suite, [ending for ending, _, _ in files])
    order = sorted(range(len(files)), key=lambda i: files[i][0] == ".json")  # the .json last
    temps: list[Path] = []
    try:
        for ending, text, newline in files:
            temp = out_dir / f".{suite}{ending}.{uuid4().hex}.tmp"  # no report name, no *.json
            with temp.open("x", encoding="utf-8", newline=newline) as f:
                temps.append(temp)
                f.write(text)
        for stem in _stems(suite, now=now):
            paths = [out_dir / f"{stem}{ending}" for ending, _, _ in files]
            if any(path.exists() for path in paths):  # a hint only: the link decides
                continue
            if _place(temps, paths, order):
                return paths
    finally:
        _remove(temps)
    raise AssertionError("unreachable")  # pragma: no cover


def _place(temps: Sequence[Path], paths: Sequence[Path], order: Sequence[int]) -> bool:
    """Link each temporary to its name in `order`; False (nothing of ours left placed, unless a
    reader holds it) when a name is taken. `os.link` never overwrites: another process's file
    stays as it is. Once the last file (the `.json`) is ours, an error removes nothing; before
    that, the file whose link was interrupted goes too when it is ours (MKC-537)."""
    placed: list[Path] = []
    linking: int | None = None  # the file being linked, not yet noted as placed
    try:
        for i in order:
            linking = i
            os.link(temps[i], paths[i])
            placed.append(paths[i])
            linking = None
    except FileExistsError:  # another process took a name after the check
        _remove_placed(placed)
        return False
    except BaseException:
        last = order[-1]
        if not _ours(temps[last], paths[last]):  # the report is not complete: take it back
            if linking is not None and _ours(temps[linking], paths[linking]):
                placed.append(paths[linking])  # linked before the interrupt, not yet noted
            _remove_placed(placed)
        raise
    return True


def _ours(temp: Path, path: Path) -> bool:
    """Whether `path` is the file of `temp` (linked to it), not another process's."""
    try:
        return os.path.samefile(temp, path)
    except OSError:
        return False


def _remove_placed(paths: Sequence[Path]) -> None:
    """Remove the placed files; one a reader holds open is tried `REMOVE_TRIES` times, then
    left and named at WARNING, so the clean-up never raises over the report or the link's own
    error (decision 258)."""
    for path in paths:
        for tries in range(1, REMOVE_TRIES + 1):
            try:
                path.unlink(missing_ok=True)
                break
            except PermissionError as error:
                if tries == REMOVE_TRIES:
                    log.warning("left %s: it could not be removed (%s)", path, error)
                else:
                    time.sleep(REMOVE_PAUSE_SECONDS)


def _remove_stale(out_dir: Path, suite: str, endings: Sequence[str]) -> None:
    """Remove this suite's temporaries (`.<suite><ending>.<uuid hex>.tmp`, for these endings
    only) older than `STALE_TEMP_SECONDS`; one that cannot be removed stays (decision 259)."""
    names = "|".join(re.escape(ending) for ending in endings)
    temp = re.compile(rf"\.{re.escape(suite)}(?:{names})\.[0-9a-f]{{32}}\.tmp")
    oldest = time.time() - STALE_TEMP_SECONDS
    for path in out_dir.iterdir():
        if not temp.fullmatch(path.name):
            continue
        try:
            if path.stat().st_mtime < oldest:
                path.unlink()
        except OSError:  # gone meanwhile, or held: the next write tries again
            continue


def _stems(suite: str, *, now: datetime) -> Iterator[str]:
    """`<ddMMyyyyHHmmss>-<suite>`, then `<ddMMyyyyHHmmss>-2-<suite>`, `-3-`, ..."""
    stamp, n = f"{now:%d%m%Y%H%M%S}", 1
    yield f"{stamp}-{suite}"
    while True:
        n += 1
        yield f"{stamp}-{n}-{suite}"


def _remove(paths: Sequence[Path]) -> None:
    for path in paths:
        path.unlink(missing_ok=True)


def regressions(previous: Mapping[str, Any], current: Mapping[str, Any]) -> list[str]:
    """The keys that passed in `previous` and are present but failing in `current`."""
    passed_before = {c["key"] for c in previous.get("cases", []) if c.get("passed")}
    return [
        c["key"] for c in current.get("cases", []) if c["key"] in passed_before and not c["passed"]
    ]


def _value(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def _list(values: Sequence[Any]) -> str:
    return ", ".join(f"`{v}`" for v in values) if values else "none"


def markdown(report: Mapping[str, Any], *, now: datetime) -> str:
    """The report for people: what was run, on what, at what cost, and every case."""
    lines = [f"# Eval report: {report['suite']}", ""]
    lines += [
        f"- **Suite:** {report['suite']}",
        f"- **Split:** {report['split']}",
        f"- **Written:** {now:%d.%m.%Y %H:%M}",
    ]
    if report.get("run_id") is not None:
        lines.append(f"- **Run:** {report['run_id']}")
    lines += [
        f"- **Models:** {_list(report.get('models', []))}",
        f"- **Prompt versions:** {_list(report.get('prompt_versions', []))}",
        f"- **Spend (EUR):** {report.get('spend_eur')}",
    ]
    if "run_spend_eur" in report:
        lines.append(f"- **Spend of the whole run (EUR):** {report['run_spend_eur']}")
    sizes = ", ".join(f"{k} {v}" for k, v in report.get("set_sizes", {}).items())
    lines.append(f"- **Set sizes:** {sizes}")
    for operator, counts in report.get("operators", {}).items():
        shown = ", ".join(f"{k} {v}" for k, v in counts.items())
        lines.append(f"- **Set sizes of {operator}:** {shown}")
    notes = report.get("notes", [])
    if notes:
        lines += ["", "## Notes", "", *(f"- {n}" for n in notes)]
    metrics = dict(report.get("metrics", {}))
    fields = metrics.pop("fields", {})
    lines += ["", "## Metrics", ""]
    lines += [f"- **{name}:** {_value(value)}" for name, value in metrics.items()]
    if not metrics and not fields:
        lines.append("- none (the scores are per case)")
    if fields:
        lines += ["", "| Field | TP | FP | FN | Precision | Recall |", "|" + " --- |" * 6]
        for name, f in fields.items():
            lines.append(
                f"| {name} | {f['tp']} | {f['fp']} | {f['fn']} | {_value(f['precision'])} "
                f"| {_value(f['recall'])} |"
            )
    baseline = report.get("baseline")
    if baseline:
        lines += ["", "## Baseline", "", f"- **Method:** {baseline.get('method')}"]
        for name, f in baseline.get("fields", {}).items():
            lines.append(
                f"- **{name}:** TP {f['tp']}, FP {f['fp']}, FN {f['fn']}, precision "
                f"{_value(f['precision'])}, recall {_value(f['recall'])}"
            )
    lines += ["", "## Cases", ""]
    cases = report.get("cases", [])
    if not cases:
        lines.append("No cases.")
    else:
        # MKC-620.1: an E6 case's `outputs` (whole drafts) stay in the JSON only.
        columns = [k for k in cases[0] if k not in ("key", "outputs")]
        lines.append("| Key | " + " | ".join(columns) + " |")
        lines.append("| --- |" + " --- |" * len(columns))
        for case in cases:
            cells = [
                "not drafted" if c == "misses" and case.get("drafted") is False
                else _cell(c, case.get(c))
                for c in columns
            ]  # fmt: skip
            lines.append(f"| {case['key']} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _cell(column: str, value: Any) -> str:
    if isinstance(value, bool):
        if column == "passed":
            return "pass" if value else "fail"
        return "yes" if value else "no"
    if isinstance(value, Mapping):
        return (
            "; ".join(
                f"{k} " + ", ".join(f"{n} {c}" for n, c in v.items())
                if isinstance(v, Mapping)
                else f"{k} {v}"
                for k, v in value.items()
            )
            or "none"
        )
    if isinstance(value, list):
        return ", ".join(str(v) for v in value) or "none"
    return _value(value)
