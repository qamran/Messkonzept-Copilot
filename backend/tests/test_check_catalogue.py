"""MKC-30 success criterion 2 "Berlin fully extracted and approved once, end to end (counts
in the status doc)": `scripts/check_catalogue.py`.

Pinned format. In `docs/241120261430-project-status.md`, the section whose `## ` heading
starts with `## Commit and catalogue (MKC-30)` holds this line:

    - **Berlin end to end:** <I> items, <C> committed, <R> rejected, <F> failed

Whole numbers; I >= 1, C >= 1 and C + R + F = I (every item settled, the run `done`). More
text may follow. `problems(root) -> list[str]` is empty when the line is there; the script
exits 1 otherwise. `test_the_repo_passes` stays red until the user's approval pass.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

STATUS = Path("docs/241120261430-project-status.md")
HEADING = "## Commit and catalogue (MKC-30)"
GOOD = "- **Berlin end to end:** 26 items, 22 committed, 3 rejected, 1 failed (run 41)."


def problems(root: Path) -> list[str]:
    import check_catalogue

    found = check_catalogue.problems(root)
    assert isinstance(found, list)
    return found


def status(tmp_path: Path, *sections: str) -> Path:
    path = tmp_path / STATUS
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "\n\n".join(("# Project status", "## Where we are\n\n- something", *sections))
    path.write_text(body + "\n", encoding="utf-8")
    return tmp_path


def section(*lines: str) -> str:
    return "\n".join((HEADING, "", "- **State:** in progress", *lines))


def test_the_repo_passes() -> None:
    assert problems(ROOT) == []


def test_the_line_in_the_section_passes(tmp_path: Path) -> None:
    assert problems(status(tmp_path, section(GOOD), "## Open items\n\n- none")) == []


def test_no_failures_or_rejects_pass(tmp_path: Path) -> None:
    line = "- **Berlin end to end:** 26 items, 26 committed, 0 rejected, 0 failed"
    assert problems(status(tmp_path, section(line))) == []


def test_no_section_fails(tmp_path: Path) -> None:
    assert problems(status(tmp_path, "## Review queue (MKC-29)\n\n" + GOOD))


def test_the_line_in_another_section_fails(tmp_path: Path) -> None:
    assert problems(status(tmp_path, section(), "## Open items\n\n" + GOOD))


def test_a_section_without_the_line_fails(tmp_path: Path) -> None:
    found = problems(status(tmp_path, section("- **LLM spend (MKC-30):** EUR 0.10")))
    assert found
    assert any("Berlin end to end" in p for p in found)


@pytest.mark.parametrize(
    "line",
    [
        "- **Berlin end to end:** 0 items, 0 committed, 0 rejected, 0 failed",
        "- **Berlin end to end:** 26 items, 0 committed, 25 rejected, 1 failed",
        "- **Berlin end to end:** 26 items, 22 committed, 3 rejected, 0 failed",
        "- **Berlin end to end:** 26 items, 22 committed, 3 rejected, 2 failed",
        "- **Berlin end to end:** <I> items, <C> committed, <R> rejected, <F> failed",
        "- **Berlin end to end:** 26 items, 22 committed",
        "- Berlin end to end: 26 items, 22 committed, 3 rejected, 1 failed",
    ],
    ids=["no-items", "none-committed", "unsettled", "too-many", "placeholder", "short", "plain"],
)
def test_an_incomplete_line_fails(tmp_path: Path, line: str) -> None:
    assert problems(status(tmp_path, section(line)))


def test_the_script_exits_1_on_problems() -> None:
    import subprocess

    script = ROOT / "scripts" / "check_catalogue.py"
    assert script.is_file()
    result = subprocess.run(
        [sys.executable, str(script)], cwd=ROOT, capture_output=True, text=True, check=False
    )
    assert result.returncode == (1 if problems(ROOT) else 0), result.stdout + result.stderr
