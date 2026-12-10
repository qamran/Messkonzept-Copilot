"""MKC-655 fault 3: the "Z" consumer meter is repeated in a draft.

Seen in Berlin production run 3 (edition `4e12c90f`, 10.12.2026): a draft listed the consumer
meter `Z` more than once. The review form refuses two meters with one label
(`frontend/src/lib/messkonzept.ts` `checkForm`: same `label` string), so the reviewer could
not approve or edit the draft without first deleting meters by hand. The code rules are
silent on it today (`label_findings` and `levels` collapse repeats). The saved drafts of
concepts 6 to 6.3 held four identical `Z` meters each (same purpose, directions, upstream),
which `test_an_exact_repeat_of_a_meter_is_dropped` replays.

Pinned interfaces:

- `MesskonzeptDraft` (module `mkc.extraction.draft`) drops a meter that repeats an earlier
  meter exactly (every field equal), keeping the first and the order. `save_draft`'s
  arguments (`SaveDraftArgs.draft`) are a `MesskonzeptDraft`, so the stored body
  (`mkc.harness.drafts.draft_body`) has each such meter once. No schema field changes.
- `mkc.extraction.validate.repeated_label_errors(draft: MesskonzeptDraft) -> list[dict]`:
  one error `meter_label_repeated` (field `label`) per label that two meters which differ
  still share. `validate_draft` (and so `check_draft` in the review queue) reports it.
"""

from typing import Any

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from tests.extraction.diagrams import PV_PAGE, bench, clean, vision_model
from tests.extraction.validation import (
    Z1,
    Z2,
    document,
    draft,
    errors,
    lbs_bullet,
    meter,
    naming,
    rationale_reply,
)

REPEATED = "meter_label_repeated"
Z = meter("Z", "Bezug", ["Bezug"], "Z1")  # the consumer meter under Z1
Z_ELSEWHERE = meter("Z", "Bezug", ["Bezug"], "Z2")  # same label, another place in the tree


def _body(*meters: dict[str, Any], digest: str = "0" * 64) -> dict[str, Any]:
    return draft(digest, meters=[Z1, Z2, *meters])


# --- an exact repeat is dropped before the draft is stored -----------------------------------


def test_an_exact_repeat_of_a_meter_is_dropped() -> None:
    from mkc.extraction.draft import MesskonzeptDraft

    parsed = MesskonzeptDraft.model_validate(_body(Z, dict(Z), dict(Z)))
    assert [m.label for m in parsed.meters] == ["Z1", "Z2", "Z"]


def test_the_stored_body_has_the_meter_once() -> None:
    """The `save_draft` path: the tool's arguments, then the body `save_draft` writes."""
    from mkc.harness.drafts import draft_body
    from mkc.harness.registry import SaveDraftArgs

    args = SaveDraftArgs.model_validate({"draft": _body(Z, dict(Z))})
    labels = [m["label"] for m in draft_body(args)["meters"]]
    assert labels == ["Z1", "Z2", "Z"], labels


# --- meters that differ but share a label are an error ---------------------------------------


def _parsed(*meters: dict[str, Any]) -> Any:
    from mkc.extraction.draft import MesskonzeptDraft

    return MesskonzeptDraft.model_validate(_body(*meters))


def test_two_different_meters_with_one_label_are_an_error() -> None:
    from mkc.extraction.validate import repeated_label_errors

    found = repeated_label_errors(_parsed(Z, Z_ELSEWHERE))
    assert [f["code"] for f in found] == [REPEATED], found
    assert found[0]["label"] == "Z"


def test_distinct_labels_are_no_error() -> None:
    from mkc.extraction.validate import repeated_label_errors

    assert repeated_label_errors(_parsed(Z)) == []


def test_validate_draft_reports_a_repeated_label(engine: Engine) -> None:
    """Through the registry, on concept 3's page (it prints `Z1` and `Z2`): a draft whose
    two meters differ but are both `Z2` is a `meter_label_repeated` error."""
    clean(engine)
    db: sessionmaker[Session] = sessionmaker(engine)
    b = bench(db, vision_model(rationale_reply()), document(pv_extra=[lbs_bullet()]))
    other_z2 = meter("Z2", "Bezug", ["Bezug"], "Z1")
    body = draft(b.digest, meters=[Z1, Z2, other_z2])
    result = b.call(b.item_env(PV_PAGE), "validate_draft", draft=body)
    assert naming(errors(result), REPEATED, "Z2"), result.data
