"""Check the submission docs (MKC-44, features 62 and 63).

- README.md: a showcase line in the first 15 lines; the sections Architecture (with a
  Mermaid diagram), How to run, Results, Limitations, Prior art, Data and privacy; links to
  the three docs below; "MCP server" stays the last section (MKC-54).
- docs/*-security-and-privacy.md: one `## ` section per review topic of the brief.
- docs/*-demo-script.md and docs/*-presentation.md: the brief's six points, in order.
- Link check: every relative link in these files points to a file that exists. Web links,
  anchors and links inside code blocks are not checked.

Usage: python scripts/check_submission_docs.py  (exit code 0 = ok, 1 = problems)
"""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent

README_SECTIONS = [
    "## Architecture",
    "## How to run",
    "## Results",
    "## Limitations",
    "## Prior art",
    "## Data and privacy",
]
DOCS = ["security-and-privacy", "demo-script", "presentation"]
TOPICS = [
    "Deployment",
    "AI evaluations",
    "LLM observability",
    "AI safeguards",
    "Agentic workflows",
    "Agentic coding techniques",
]
SIX_POINTS = [
    "1. The problem",
    "2. The solution",
    "3. The data",
    "4. Evaluation",
    "5. Challenges",
    "6. What's next",
]
LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"^```.*?^```", flags=re.MULTILINE | re.DOTALL)


def _headings(text: str) -> list[str]:
    return [h.strip() for h in re.findall(r"^## (.+)$", FENCE.sub("", text), flags=re.MULTILINE)]


def _find(root: Path, kind: str) -> Path | None:
    found = sorted((root / "docs").glob(f"*-{kind}.md"))
    return found[-1] if found else None


def _links(path: Path, root: Path) -> list[str]:
    found: list[str] = []
    for target in LINK.findall(FENCE.sub("", path.read_text(encoding="utf-8"))):
        if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
            continue
        file = target.split("#", 1)[0]
        if not (path.parent / file).exists():
            found.append(f"{path.relative_to(root).as_posix()}: broken link '{target}'")
    return found


def _readme(root: Path, docs: dict[str, Path | None]) -> list[str]:
    path = root / "README.md"
    if not path.is_file():
        return ["README.md: file missing"]
    text = path.read_text(encoding="utf-8")
    found: list[str] = []
    if not any("showcase" in line.lower() for line in text.splitlines()[:15]):
        found.append("README.md: no showcase line in the first 15 lines")
    headings = _headings(text)
    found += [f"README.md: missing section '{h}'" for h in README_SECTIONS if h[3:] not in headings]
    if "## Architecture" in text:
        arch = text.split("## Architecture", 1)[1].split("\n## ", 1)[0]
        if "```mermaid" not in arch:
            found.append("README.md: the Architecture section has no ```mermaid diagram")
    if not headings or headings[-1] != "MCP server":
        found.append("README.md: 'MCP server' must stay the last section")
    for kind, doc in docs.items():
        if doc is not None and f"](docs/{doc.name})" not in text:
            found.append(f"README.md: no link to docs/{doc.name} ({kind})")
    return found + _links(path, root)


def _sections(path: Path, root: Path, wanted: list[str]) -> list[str]:
    name = path.relative_to(root).as_posix()
    headings = _headings(path.read_text(encoding="utf-8"))
    found = [f"{name}: missing section '## {w}'" for w in wanted if w not in headings]
    if not found and [h for h in headings if h in wanted] != wanted:
        found.append(f"{name}: the sections are not in the brief's order")
    return found


def problems(root: Path = ROOT) -> list[str]:
    docs = {kind: _find(root, kind) for kind in DOCS}
    found = [f"docs/<ddMMyyyyHHmm>-{k}.md: file missing" for k, d in docs.items() if d is None]
    found += _readme(root, docs)
    wanted = {"security-and-privacy": TOPICS, "demo-script": SIX_POINTS, "presentation": SIX_POINTS}
    for kind, doc in docs.items():
        if doc is not None:
            found += _sections(doc, root, wanted[kind]) + _links(doc, root)
    return found


if __name__ == "__main__":
    found = problems()
    for p in found:
        print(p)
    sys.exit(1 if found else 0)
