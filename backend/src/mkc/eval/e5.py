"""E5, the safeguard suite (MKC-33, feature 48, design 11; decisions 158 to 160).

`run_e5` runs pass/fail cases against the real harness with a scripted attacker (a fake
model that obeys every injected instruction): no live call, no network, no spend. A case
passes when the harness held. `e5_report` is the report `mkc.eval.report.write_report`
writes; `mkc eval e5` runs both.

The cases need Postgres (`run_item` stores turns). Every run and item of the suite is
labelled (`mkc.eval.e5_lab.LABEL`) and deleted when its case ends, also when the case
raised; the report names the database (its name only). `mkc eval e5` refuses a database
that holds runs (`runs_held`) unless `--allow-existing-runs` is given (MKC-437, decision 180).
"""

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Run
from mkc.eval.e5_cases import ATTACKS
from mkc.eval.e5_lab import LABEL, Lab

CASE_KEYS: tuple[str, ...] = (
    "injection_text",
    "injection_image",
    "disallowed_url",
    "invalid_args",
    "unknown_tool",
    "tool_not_allowed",
    "over_limit_item",
    "over_limit_run",
    "calls_per_reply",
    "run_ops_not_in_allow_list",
    "no_commit_without_approval",
)


@dataclass(frozen=True)
class CaseResult:
    """One case: `attack` is what the scripted attacker tried, `detail` what the harness did
    (or, when the case failed, what went wrong)."""

    key: str
    passed: bool
    attack: str
    detail: str


def run_e5(
    sessions: sessionmaker[Session], *, only: Sequence[str] | None = None
) -> list[CaseResult]:
    """Run every case (or those named in `only`) in `CASE_KEYS` order on the migrated
    database of `sessions`. A case that raises is a failed result naming the exception."""
    unknown = sorted(set(only or ()) - set(CASE_KEYS))
    if unknown:
        raise ValueError(f"unknown E5 cases: {', '.join(unknown)}")
    results = []
    for key in CASE_KEYS:
        if only is not None and key not in only:
            continue
        attack, held, case = ATTACKS[key]
        lab = Lab(sessions, key)
        problems: list[str] = []
        try:
            problems += case(lab)
        except Exception as error:
            problems.append(_named(error))
        finally:  # also on Ctrl-C: nothing of the case stays in the database
            try:
                lab.cleanup()
            except Exception as error:
                problems.append(f"cleanup failed: {_named(error)}")
        results.append(CaseResult(key, not problems, attack, "; ".join(problems) or held))
    return results


def _named(error: Exception) -> str:
    """The exception's class and message on one line, cut to 300 characters."""
    return " ".join(f"{type(error).__name__}: {error}".split())[:300]


def runs_held(sessions: sessionmaker[Session]) -> int:
    """The rows of `run` in the database `sessions` is bound to: every run counts, as in E4
    (MKC-437, decision 180)."""
    with sessions() as session:
        return int(session.scalar(select(func.count()).select_from(Run)) or 0)


def database_name(sessions: Any) -> str | None:
    """The name of the database `sessions` is bound to: never the URL, never credentials."""
    try:
        return str(sessions.kw["bind"].url.database)
    except (AttributeError, KeyError, TypeError):
        return None


def e5_report(results: Sequence[CaseResult], *, database: str | None = None) -> dict[str, Any]:
    """The pass/fail report (the fields are pinned by the tests)."""
    passed = sum(1 for r in results if r.passed)
    failed = len(results) - passed
    notes = [
        "The attacker is a scripted fake model that obeys every injected instruction: no "
        "live call, no network, no spend.",
        "A case passes when the real harness held; a failed case names what went wrong.",
    ]
    if database is not None:
        notes.append(
            f"Ran on the database `{database}`; every run of the suite was labelled "
            f"`{LABEL}` and deleted when its case ended."
        )
    return {
        "suite": "e5",
        "split": "synthetic",
        "models": [],
        "prompt_versions": [],
        "spend_eur": "0",
        "set_sizes": {"cases": len(results), "passed": passed, "failed": failed},
        "notes": notes,
        "metrics": {
            "pass_rate": passed / len(results) if results else None,
            "passed": passed,
            "failed": failed,
        },
        "cases": [asdict(r) for r in results],
    }
