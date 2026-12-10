"""MKC-570 (lane G, ruling G-570-9), red tests by the development agent: `check_agents.py`.

The docs-drift pass is gone (decision 114 replaced): `check_agents.py` no longer requires the
term. In its place it checks the new rules in the role bullets: the review agent checks the
docs against the head, and (MKC-647, decision 303) the coordinator starts no full-suite
run: `backend-full` runs only on `workflow_dispatch` (the label `full-tests` is gone).
"""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_agents  # noqa: E402


def _root(tmp_path: Path, edit: str, old: str, new: str) -> Path:
    """A copy of AGENTS.md and CLAUDE.md with `old` replaced by `new` in the bullet `edit`."""
    for name in ("AGENTS.md", "CLAUDE.md"):
        shutil.copy(ROOT / name, tmp_path / name)
    agents = tmp_path / "AGENTS.md"
    lines = agents.read_text(encoding="utf-8").splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if line.startswith(edit) and old in line]
    assert len(hits) == 1, (edit, old)
    lines[hits[0]] = lines[hits[0]].replace(old, new)
    agents.write_text("".join(lines), encoding="utf-8")
    return tmp_path


def test_the_head_passes() -> None:
    assert check_agents.problems(ROOT) == []


def test_the_drift_pass_is_no_longer_a_required_term() -> None:
    assert "docs-drift pass" not in [t.lower() for t in check_agents.TERMS]
    assert "docs-drift pass" not in check_agents.ROLE_RULES.values()


def test_the_review_agent_must_check_the_docs_against_the_head(tmp_path: Path) -> None:
    root = _root(tmp_path, "- **Review agent", "against the head", "somewhere")
    found = check_agents.problems(root)
    assert [p for p in found if "Review agent" in p and "against the head" in p], found


def test_the_coordinator_must_name_the_by_hand_full_suite(tmp_path: Path) -> None:
    root = _root(tmp_path, "- **Coordinator", "`workflow_dispatch`", "`push`")
    found = check_agents.problems(root)
    assert [p for p in found if "Coordinator" in p and "workflow_dispatch" in p], found
