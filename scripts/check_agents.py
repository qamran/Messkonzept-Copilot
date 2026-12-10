"""Check that AGENTS.md holds the project rules and CLAUDE.md is one line pointing to it (MKC-3).

Usage: python scripts/check_agents.py  (exit code 0 = ok, 1 = problems)
"""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent

SECTIONS = [
    "## Project purpose",
    "## Roles",
    "## Ticket flow",
    "## Parallel lanes",  # MKC-168, decision 61
    "## Commits",
    "## Tests first",
    "## Docs stay current",
    "## Data rules",
    "## Model rules",
    "## Safety rules",
    "## Review agent checklist",
]

# Rules that must be stated somewhere in AGENTS.md (case-insensitive).
TERMS = [
    "Opus 5.5",
    "Fable",
    "HANDOFF.md",
    "qamran",
    "MKC-<n>: <summary>",
    "Refs: qamran/Messkonzept-Copilot#",
    "200 lines",
    "mako",
    "PDF",
    "synthetic",
    "ModelClient",
    "zero-data-retention",
    "side-effect",
    "pending_deployments",  # the coordinator approves the deploy gates (decisions 51, 61)
    # MKC-168, decision 61: parallel lanes
    "Coordinator",
    "Test agent",
    "handoff/lane-",
    "scripts/pre_pr.sh",
    "merge queue",
    "gh pr checks",
    "test_single_migration_head",
    "worktree",
    # MKC-309, decision 114: stale docs are caught before review (MKC-570, decision 281: no
    # separate docs-drift pass; the review agent checks the docs against the head)
    "docs-fresh pass",
    "scripts/pr_docs_report.py",
    # MKC-570, decision 279: selected tests while building; MKC-647, decision 303: the full
    # suite only when started by hand
    "select_tests.py",
    "PRE_PR_FULL=1",
    "backend-full",
    "workflow_dispatch",
    # MKC-396, decision 142: the faster merge loop
    "only when GitHub reports a conflict",
    "docs-only gate",
]

# MKC-309.2: each role's bullet under "## Roles" names its own pass (case-insensitive).
# MKC-570 (decision 281): the coordinator's docs-drift pass is gone, and the review agent
# checks the docs against the head. MKC-647 (decision 303): the coordinator starts no
# full-suite run (`backend-full` only on `workflow_dispatch`).
ROLE_RULES = {
    "- **Coordinator": "workflow_dispatch",
    "- **Development agent": "docs-fresh pass",
    "- **Review agent": "against the head",
}

# MKC-334, decision 131: ticket-flow step 4 named the PR-naming step. MKC-396 (decision
# 142) dropped it: step 4 names the gate, the `--pr <n>` body check and the docs-only gate
# (case-sensitive), and no PR-naming commit (`PR #<n>`).
STEP_4 = ["pre_pr.sh", "--pr <n>", "docs-only"]
STEP_4_GONE = "PR #<n>"

# MKC-396, decision 142: each bullet (by its start) names its rule (case-sensitive).
BULLET_RULES = {
    "- **Merge queue:**": ["only when GitHub reports a conflict", "migration", "uv.lock"],
    "- **Coordinator": ["`ci` run on `main`", "docs-only PR"],
    "  - Status doc": ["coordinator only", "Lanes never edit the status doc"],
    "- [ ] **Docs updated:**": ["touches no status-doc line"],
    # MKC-585, decision 282: HANDOFF.md outside git; docs-only PRs get no label and no review
    "**Restart files.**": ["internal/HANDOFF.md", "decision 282"],
    "- **Review agent": ["docs-only PR"],
    "5. When a code PR": ["docs-only PR"],
    "- **The coordinator's own changes**": ["docs-only PR", "no review agent"],
}

# MKC-334, decision 131 (5): the installed commit-msg hook is a hand-written shell hook; an
# install that writes the commit-msg hook (`--hook-type commit-msg`) moves it to
# `commit-msg.legacy` and every commit fails. A plain `pre-commit install` writes only
# `.git/hooks/pre-commit` (the config sets no `default_install_hook_types`), so it may be
# named. Every file that names the commit-msg install warns in the same clause.
WARNINGS = ("never", "do not", "don't")
SHELL_HOOK = ("commit-msg.legacy", "/bin/sh")
COMMIT_MSG_INSTALL = "hook-type commit-msg"
HOOK_FILES = [
    "README.md",
    ".pre-commit-config.yaml",
    "scripts/commit_msg_hook.py",
    "docs/241120261430-project-status.md",
]


def _warns(sentence: str) -> bool:
    return any(w in sentence.lower() for w in WARNINGS)


def _sentences(text: str) -> list[str]:
    """Sentences and `;` clauses of each line."""
    return [s for line in text.splitlines() for s in re.split(r"(?<=[.;])\s+", line)]


def _step_4(text: str) -> str:
    start = text.find("## Ticket flow")
    if start == -1:
        return ""
    end = text.find("\n## ", start + 1)
    section = text[start : end if end != -1 else len(text)]
    first = section.find("\n4. ")
    if first == -1:
        return ""
    last = section.find("\n5. ", first)
    return section[first : last if last != -1 else len(section)]


def unwarned_installs(name: str, text: str) -> list[str]:
    """Sentences that name the commit-msg install without a warning."""
    return [
        f"{name}: names the commit-msg hook install without a warning: '{s.strip()}'"
        for s in _sentences(text)
        if COMMIT_MSG_INSTALL in s and not _warns(s)
    ]


def hook_and_step_problems(text: str) -> list[str]:
    found = unwarned_installs("AGENTS.md", text)
    if not any(
        "pre-commit install" in s and COMMIT_MSG_INSTALL in s and _warns(s)
        for s in _sentences(text)
    ):
        found.append("AGENTS.md: no warning against `pre-commit install --hook-type commit-msg`")
    if not any(h in text for h in SHELL_HOOK):
        found.append("AGENTS.md: does not name the installed shell hook (/bin/sh)")
    step = _step_4(text)
    found += [f"AGENTS.md: ticket-flow step 4 does not name '{w}'" for w in STEP_4 if w not in step]
    if STEP_4_GONE in step:
        found.append(f"AGENTS.md: ticket-flow step 4 names a PR-naming commit ('{STEP_4_GONE}')")
    return found


def bullet_problems(text: str) -> list[str]:
    found: list[str] = []
    for start, rules in BULLET_RULES.items():
        line = next((l for l in text.splitlines() if l.startswith(start)), "")
        found += [f"AGENTS.md: bullet '{start.strip()}' does not name '{r}'" for r in rules if r not in line]
    return found


# MKC-305, decision 132: the "Restart files" paragraph names the check that fails a
# written time later than its commit.
RESTART_FILES = ["pr_docs_report.py", "later than"]


def restart_files_problems(text: str) -> list[str]:
    line = next((l for l in text.splitlines() if l.startswith("**Restart files.**")), "")
    return [f"AGENTS.md: \"Restart files\" does not name '{w}'" for w in RESTART_FILES if w not in line]


# The review agent checklist must cover these (case-insensitive), inside its section.
CHECKLIST = [
    "success criteria",
    "tests prove",
    "global constraints",
    "docs updated",
    "no secrets",
]


def problems(root: Path = ROOT) -> list[str]:
    found: list[str] = []
    agents = root / "AGENTS.md"
    if not agents.is_file():
        found.append("AGENTS.md: file missing")
    else:
        text = agents.read_text(encoding="utf-8")
        lower = text.lower()
        found += [f"AGENTS.md: missing section '{s}'" for s in SECTIONS if s not in text]
        found += [f"AGENTS.md: missing rule term '{t}'" for t in TERMS if t.lower() not in lower]
        start = text.find("## Review agent checklist")
        if start != -1:
            end = text.find("\n## ", start + 1)
            section = text[start : end if end != -1 else len(text)].lower()
            found += [f"AGENTS.md: review checklist missing '{c}'" for c in CHECKLIST if c not in section]
        found += hook_and_step_problems(text)
        found += restart_files_problems(text)
        found += bullet_problems(text)
        for bullet, rule in ROLE_RULES.items():
            line = next((l for l in text.splitlines() if l.startswith(bullet)), "")
            if rule not in line.lower():
                found.append(f"AGENTS.md: role '{bullet[4:]}' does not name the {rule}")

    for rel in HOOK_FILES:
        path = root / rel
        if path.is_file():
            found += unwarned_installs(rel, path.read_text(encoding="utf-8"))

    claude = root / "CLAUDE.md"
    if not claude.is_file():
        found.append("CLAUDE.md: file missing")
    else:
        lines = [l for l in claude.read_text(encoding="utf-8").splitlines() if l.strip()]
        if len(lines) != 1:
            found.append(f"CLAUDE.md: expected exactly one line, found {len(lines)}")
        if not any("AGENTS.md" in l for l in lines):
            found.append("CLAUDE.md: does not point to AGENTS.md")
    return found


if __name__ == "__main__":
    found = problems()
    for p in found:
        print(p)
    sys.exit(1 if found else 0)
