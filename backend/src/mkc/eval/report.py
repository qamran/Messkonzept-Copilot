"""Versioned eval reports and the per-case diff (MKC-31.5, design 11.5, decision 55).

A report is written twice: `<ddMMyyyyHHmmss>-<suite>.json` (the data) and `.md` (for people),
local time, into `REPORTS_DIR` (the repo's `eval/reports/`) unless told otherwise. A `-2`,
`-3` ... goes before the suite when that stem is taken, so two reports never overwrite each
other (MKC-436, decision 171); reports written before keep their minute names. Every file
is created exclusively (`open(..., "x")`): when one name of a stem is taken, even by a
process that took it after the check, the files made for that stem are removed and the
report moves to the next suffix (MKC-457, decision 175). It names
its model ids, prompt versions, spend in EUR and set sizes, and holds pass or fail per case,
so `regressions` can list the cases that passed before and fail now.
"""

import json
from collections.abc import Iterator, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

REPORTS_DIR = Path(__file__).resolve().parents[4] / "eval" / "reports"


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
    """Create every file of `files` on the first `<ddMMyyyyHHmmss>[-<n>]-<suite>` stem where
    all of them can be made exclusively, and return their paths in order. A name taken on a
    stem removes the files made there and moves on; any other error removes them and raises."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for stem in _stems(suite, now=now):
        paths = [out_dir / f"{stem}{ending}" for ending, _, _ in files]
        if any(path.exists() for path in paths):  # a hint only: the exclusive open decides
            continue
        made: list[Path] = []
        try:
            for path, (_, text, newline) in zip(paths, files, strict=True):
                with path.open("x", encoding="utf-8", newline=newline) as f:
                    made.append(path)
                    f.write(text)
        except FileExistsError:  # another process took a name after the check
            _remove(made)
            continue
        except BaseException:
            _remove(made)
            raise
        return paths
    raise AssertionError("unreachable")  # pragma: no cover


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
        columns = [k for k in cases[0] if k != "key"]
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
