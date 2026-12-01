"""MKC-31 review round 1 (coordinator ruling N2, decision 105 (1)): E1 never scores a
reviewer's edit as extractor output. An `edit` decision overwrites `Draft.body`, so an
edited item is scored from the draft its `save_draft` call sent; when no such call is
stored, the case is left out of the metrics and listed with the reason. N3: an undrafted
case reads "not drafted" in the Markdown report.

Same synthetic run as `test_eval_cli.py` (its fixtures are reused); no model call.
"""

import hashlib
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Draft, Item, ReviewDecision, Turn
from tests.eval.bench import G_ON_Z2, as_extracted, concept, key
from tests.eval.test_eval_cli import bench as bench  # a fixture
from tests.eval.test_eval_cli import run_e1, written


def edit_71(sessions: sessionmaker[Session], *, with_save: bool) -> None:
    """A reviewer edits 7.1's draft to the full gold body (the inverter added). With
    `with_save`, the item's turns hold the `save_draft` call of the extractor's draft."""
    original = as_extracted(concept("7.1", components=[dict(G_ON_Z2)]))
    edited = as_extracted(concept("7.1"))
    with sessions() as session, session.begin():
        item = session.scalars(select(Item).where(Item.concept_key == "7.1")).one()
        draft = session.scalars(select(Draft).where(Draft.item_id == item.id)).one()
        draft.body = edited
        if with_save:
            result = {"ok": True, "error": None, "data": {"saved": True}}
            session.add(
                Turn(
                    item_id=item.id,
                    number=2,
                    assistant={
                        "role": "assistant", "content": "", "images": [], "tool_call_id": None,
                        "tool_calls": [{"id": "s1", "name": "save_draft",
                                        "args": {"draft": original}}],
                    },
                    tool_results=[{"name": "save_draft", "result": result, "tool_call_id": "s1"}],
                    cost_eur=Decimal("0"),
                )
            )  # fmt: skip
        digest = hashlib.sha256(json.dumps(edited, sort_keys=True).encode()).hexdigest()
        session.add(
            ReviewDecision(
                idempotency_key="edit-71", draft_id=draft.id, item_id=item.id, action="edit",
                reason=None, override_reason=None, request_hash="0" * 64, body_hash=digest,
                status_code=200, response={}, decided_by="user_test_admin",
            )
        )  # fmt: skip


def test_an_edited_item_is_scored_from_the_extractors_draft(
    bench: dict[str, Any], sessions: sessionmaker[Session]
) -> None:
    edit_71(sessions, with_save=True)
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e1")
    cases = {c["key"]: c for c in report["cases"]}
    assert cases[key("7.1")]["edited"] is True
    assert cases[key("7.1")]["passed"] is False  # the extractor missed the inverter
    assert cases[key("4.4")]["edited"] is False
    assert report["set_sizes"] == {"gold": 3, "drafted": 2, "edited": 1}
    assert report["metrics"]["fields"]["components"]["fn"] == 3


def test_an_edited_item_without_its_save_draft_is_left_out(
    bench: dict[str, Any], sessions: sessionmaker[Session]
) -> None:
    edit_71(sessions, with_save=False)
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e1")
    assert key("7.1") not in {c["key"] for c in report["cases"]}
    assert report["excluded"] == [
        {"key": key("7.1"), "reason": "edited by a reviewer; no save_draft call in its turns"}
    ]
    assert report["set_sizes"] == {"gold": 2, "drafted": 1, "edited": 1}
    assert report["metrics"]["count"] == 2
    assert key("7.1") in next(bench["out"].glob("*-e1.md")).read_text(encoding="utf-8")


def test_an_undrafted_case_reads_not_drafted(bench: dict[str, Any]) -> None:
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    text = next(Path(bench["out"]).glob("*-e1.md")).read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith(f"| {key('5.1')} |"))
    assert "not drafted" in row
    assert "none" not in row
