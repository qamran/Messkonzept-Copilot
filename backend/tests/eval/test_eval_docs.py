"""MKC-31 success criteria on the docs: the results summarised in the status doc, and
`eval/iterations.md` started (decision 55, design 11.6)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STATUS = ROOT / "docs" / "241120261430-project-status.md"
ITERATIONS = ROOT / "eval" / "iterations.md"
HEADING = "## Evaluation (MKC-31)"


def section(text: str, heading: str) -> str:
    start = text.index(heading)
    end = text.find("\n## ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


def test_the_status_doc_summarises_the_results() -> None:
    text = STATUS.read_text(encoding="utf-8")
    assert HEADING in text
    body = section(text, HEADING)
    for expected in ("E1", "E2", "E9", "baseline", "EUR", "test split"):
        assert expected in body, expected


def test_the_iteration_log_is_started() -> None:
    assert ITERATIONS.is_file()
    text = ITERATIONS.read_text(encoding="utf-8")
    assert text.startswith("# ")
    for expected in ("before", "after", "cases"):
        assert expected in text.lower(), expected
