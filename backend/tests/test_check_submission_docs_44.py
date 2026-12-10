"""MKC-44 (features 62 and 63): `scripts/check_submission_docs.py` checks the submission docs.

- README.md: the showcase line near the top, the sections the ticket names (architecture with
  a Mermaid diagram, how to run, results, limitations, prior art, data and privacy), links to
  the three new docs, and "MCP server" stays the last section (MKC-54).
- The security and privacy notes: one section per review topic of the brief.
- The demo script and the presentation: the brief's six points, in order.
- Every relative link in these files points to a file that exists (the ticket's link check).
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_submission_docs as check  # noqa: E402

SIX_POINTS = (
    "## 1. The problem\n\nx\n\n## 2. The solution\n\nx\n\n## 3. The data\n\nx\n\n"
    "## 4. Evaluation\n\nx\n\n## 5. Challenges\n\nx\n\n## 6. What's next\n\nx\n"
)
TOPICS = "".join(
    f"## {t}\n\nx\n\n"
    for t in (
        "Deployment",
        "AI evaluations",
        "LLM observability",
        "AI safeguards",
        "Agentic workflows",
        "Agentic coding techniques",
    )
)
README = """# Messkonzept-Copilot

**Showcase:** not uploaded yet.

Purpose paragraph.

- [Security and privacy notes](docs/100000000000-security-and-privacy.md)
- [Demo script](docs/100000000000-demo-script.md)
- [Presentation](docs/100000000000-presentation.md)

## Architecture

```mermaid
flowchart LR
  a --> b
```

## How to run

x

## Results

x

## Limitations

x

## Prior art

x

## Data and privacy

x

## MCP server

x
"""


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text(README, encoding="utf-8")
    (tmp_path / "docs" / "100000000000-security-and-privacy.md").write_text(
        "# Security\n\n" + TOPICS, encoding="utf-8"
    )
    (tmp_path / "docs" / "100000000000-demo-script.md").write_text(
        "# Demo\n\n" + SIX_POINTS, encoding="utf-8"
    )
    (tmp_path / "docs" / "100000000000-presentation.md").write_text(
        "# Talk\n\n[readme](../README.md)\n\n" + SIX_POINTS, encoding="utf-8"
    )
    return tmp_path


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_a_complete_set_passes(root: Path) -> None:
    assert check.problems(root) == []


@pytest.mark.parametrize(
    "heading",
    [
        "## Architecture",
        "## How to run",
        "## Results",
        "## Limitations",
        "## Prior art",
        "## Data and privacy",
    ],
)
def test_each_readme_section_is_required(root: Path, heading: str) -> None:
    edit(root / "README.md", heading + "\n", "## Something else\n")
    assert any(heading in p for p in check.problems(root))


def test_the_architecture_needs_a_mermaid_diagram(root: Path) -> None:
    edit(root / "README.md", "```mermaid", "```text")
    assert any("mermaid" in p.lower() for p in check.problems(root))


def test_the_showcase_line_must_be_near_the_top(root: Path) -> None:
    edit(root / "README.md", "**Showcase:** not uploaded yet.\n\n", "")
    edit(root / "README.md", "## MCP server\n\nx\n", "## MCP server\n\n**Showcase:** late\n")
    assert any("showcase" in p.lower() for p in check.problems(root))


def test_mcp_server_stays_the_last_section(root: Path) -> None:
    edit(root / "README.md", "## Prior art\n", "## MCP server extra\n\nx\n\n## Prior art\n")
    (root / "README.md").write_text(
        (root / "README.md").read_text(encoding="utf-8") + "\n## Later\n\nx\n", encoding="utf-8"
    )
    assert any("last" in p for p in check.problems(root))


@pytest.mark.parametrize("kind", ["security-and-privacy", "demo-script", "presentation"])
def test_each_new_doc_must_exist_and_be_linked(root: Path, kind: str) -> None:
    (root / "docs" / f"100000000000-{kind}.md").unlink()
    assert any(kind in p for p in check.problems(root))


def test_the_readme_must_link_the_new_docs(root: Path) -> None:
    edit(root / "README.md", "- [Demo script](docs/100000000000-demo-script.md)\n", "")
    assert any("demo-script" in p for p in check.problems(root))


@pytest.mark.parametrize("topic", ["Deployment", "LLM observability", "Agentic coding techniques"])
def test_the_security_notes_cover_every_review_topic(root: Path, topic: str) -> None:
    edit(root / "docs" / "100000000000-security-and-privacy.md", f"## {topic}\n", "## Other\n")
    assert any(topic in p for p in check.problems(root))


@pytest.mark.parametrize("kind", ["demo-script", "presentation"])
def test_the_six_points_are_required(root: Path, kind: str) -> None:
    edit(root / "docs" / f"100000000000-{kind}.md", "## 4. Evaluation\n", "## 4. Results\n")
    assert any("Evaluation" in p and kind in p for p in check.problems(root))


def test_the_six_points_must_be_in_order(root: Path) -> None:
    path = root / "docs" / "100000000000-presentation.md"
    edit(path, "## 1. The problem\n\nx\n\n", "")
    path.write_text(path.read_text(encoding="utf-8") + "\n## 1. The problem\n\nx\n", "utf-8")
    assert any("order" in p for p in check.problems(root))


def test_a_broken_relative_link_fails(root: Path) -> None:
    edit(root / "docs" / "100000000000-presentation.md", "../README.md", "../MISSING.md")
    assert any("MISSING.md" in p for p in check.problems(root))


def test_web_links_and_anchors_are_not_checked_as_files(root: Path) -> None:
    edit(
        root / "README.md",
        "Purpose paragraph.",
        "Purpose [web](https://example.org/x) [anchor](#results) [file](README.md#top).",
    )
    assert check.problems(root) == []


def test_links_inside_code_blocks_are_ignored(root: Path) -> None:
    edit(root / "README.md", "  a --> b", "  a --> b\n  %% [x](nowhere.md)")
    assert check.problems(root) == []


def test_the_repo_passes() -> None:
    assert check.problems(ROOT) == []
