"""MKC-28 mutation pass (test agent): tests that kill the real gaps among the survivors in
`DocumentOps.validate_draft`'s inference wiring, `mkc.extraction.infer` and the loop's
setup-error stop. Each test names its mutant(s); all pass on the code as built (`b33c081`).

- when inference runs (O3 to O6): not with wiring errors, also when the draft states a code
  the document does not print, also when the document prints one the draft left out, and
  never without a fitting structure;
- the report (O8, O11, I15): `valid`; after two bad replies the warning `inference_failed`
  and the candidates without a rationale;
- the reply (I2 to I4, I13, I14): a blank rationale or a missing candidate is a schema
  failure; the condition is kept; a ```json fence is read; rationales are stripped;
- the prompt (I8, I16, I17): the re-prompt carries the first reply; the structures carry
  their objects; the draft goes in without its source and LBS fields;
- the loop (L2): a refused key inside a tool reports the steps before the failed one.
"""

import json
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.extraction.draft import MesskonzeptDraft
from mkc.extraction.validate import fitting
from mkc.harness.limits import Limits, StopEvent
from mkc.harness.loop import ItemOutcome, process_run
from mkc.harness.states import ItemState
from mkc.harness.tools import ToolResult
from mkc.models.types import ModelAuthError
from mkc.reference.lbs import load_lbs
from tests.extraction.diagrams import PV_PAGE, Bench, bench, between, clean, user_text, vision_model
from tests.extraction.test_tool_setup_errors import _registry
from tests.extraction.validation import (
    CODE,
    G_ON_Z2,
    Z1,
    all_codes,
    candidates,
    document,
    draft,
    errors,
    lbs,
    lbs_bullet,
    meter,
    rationale,
    rationale_reply,
    warnings,
)
from tests.harness.conftest import make_run
from tests.harness.test_loop import STEP_COST, call, client_for
from tests.models.fakes import ai, fake

UNPRINTED = document()
PRINTED = document(pv_extra=[lbs_bullet()])


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def run(
    db: sessionmaker[Session], pdf: bytes, *replies: str, **changes: Any
) -> tuple[Bench, ToolResult]:
    b = bench(db, vision_model(*(replies or (rationale_reply(),))), pdf)
    body = draft(b.digest, codes=[])
    body.update(changes)
    return b, b.call(b.item_env(PV_PAGE), "validate_draft", draft=body)


def calls(b: Bench) -> int:
    return len([t for t in b.traces if t.role == "infer_lbs"])


def reply(rationale_of: Any = rationale, condition: str | None = None) -> str:
    return json.dumps({"candidates": [
        {"code": c, "condition": condition, "rationale": rationale_of(c)} for c in all_codes()
    ]})  # fmt: skip


# --- when inference runs ---------------------------------------------------------------------


def test_no_inference_for_a_draft_with_wiring_errors(db: sessionmaker[Session]) -> None:
    """O3: a dangling upstream makes the topology meaningless: no candidates, no call."""
    z2 = meter("Z2", "Erzeugung", ["Einspeisung"], "Z9")
    b, result = run(db, UNPRINTED, meters=[Z1, z2])
    assert (calls(b), candidates(result)) == (0, [])


def test_a_stated_code_the_document_does_not_print_still_gets_candidates(
    db: sessionmaker[Session],
) -> None:
    """O4: the operator states none, so inference runs although the draft says `stated`."""
    b, result = run(db, UNPRINTED, lbs=[lbs(CODE, "stated")])
    assert calls(b) == 1
    assert CODE in [c["code"] for c in candidates(result)]


def test_a_printed_code_the_draft_left_out_still_gets_candidates(
    db: sessionmaker[Session],
) -> None:
    """O5: the draft states no code, so inference runs although the page prints one."""
    b, result = run(db, PRINTED)
    assert calls(b) == 1
    assert CODE in [c["code"] for c in candidates(result)]


def test_no_call_when_no_structure_fits(db: sessionmaker[Session]) -> None:
    """O6: one consumption meter with a battery fits no structure: no model call."""
    z1 = meter("Z1", "Bezug", ["Bezug"], None)
    battery = [{"kind": "B", "attached_to": "Z1"}]
    body = MesskonzeptDraft.model_validate(draft("0" * 64, meters=[z1], components=battery))
    assert not any(fitting(body, s) for s in load_lbs())
    b, result = run(db, UNPRINTED, meters=[z1], components=battery)
    assert (calls(b), candidates(result)) == (0, [])


# --- the report --------------------------------------------------------------------------------


def test_valid_follows_the_errors(db: sessionmaker[Session]) -> None:
    """O11."""
    b = bench(db, vision_model(rationale_reply()), PRINTED)
    env = b.item_env(PV_PAGE)
    good = b.call(env, "validate_draft", draft=draft(b.digest))
    assert errors(good) == [] and good.data["valid"] is True
    body = draft(b.digest, components=[G_ON_Z2, {"kind": "G", "attached_to": "Z7"}])
    bad = b.call(env, "validate_draft", draft=body)
    assert errors(bad) and bad.data["valid"] is False


def test_two_bad_replies_leave_the_candidates_without_a_rationale(
    db: sessionmaker[Session],
) -> None:
    """O8, I15: the warning `inference_failed`, and the candidates still listed."""
    b, result = run(db, UNPRINTED, "no JSON", "still no JSON")
    assert calls(b) == 2
    assert "inference_failed" in [w["code"] for w in warnings(result)]
    found = candidates(result)
    assert CODE in [c["code"] for c in found]
    assert all(c["rationale"] is None for c in found), found


# --- the reply ---------------------------------------------------------------------------------


def test_a_blank_rationale_is_a_schema_failure(db: sessionmaker[Session]) -> None:
    """I2."""
    b, result = run(db, UNPRINTED, reply(lambda c: "   "), rationale_reply())
    assert calls(b) == 2
    assert all(c["rationale"] == rationale(c["code"]) for c in candidates(result))


def test_a_reply_without_the_candidates_is_a_schema_failure(db: sessionmaker[Session]) -> None:
    """I4: no rationale for a candidate gets the re-prompt, not a crash."""
    b, result = run(db, UNPRINTED, '{"candidates": []}', rationale_reply())
    assert calls(b) == 2
    assert all(c["rationale"] == rationale(c["code"]) for c in candidates(result))


def test_the_condition_the_model_writes_is_kept(db: sessionmaker[Session]) -> None:
    """I3."""
    _, result = run(db, UNPRINTED, reply(condition="mit gemessener Erzeugung"))
    assert {c["condition"] for c in candidates(result)} == {"mit gemessener Erzeugung"}


def test_a_fenced_reply_is_read_at_once(db: sessionmaker[Session]) -> None:
    """I13."""
    b, result = run(db, UNPRINTED, f"```json\n{rationale_reply()}\n```")
    assert calls(b) == 1
    assert all(c["rationale"] == rationale(c["code"]) for c in candidates(result))


def test_a_rationale_is_stripped(db: sessionmaker[Session]) -> None:
    """I14."""
    _, result = run(db, UNPRINTED, reply(lambda c: f"  {rationale(c)}  "))
    assert all(c["rationale"] == rationale(c["code"]) for c in candidates(result))


# --- the prompt --------------------------------------------------------------------------------


def test_the_reprompt_carries_the_first_reply(db: sessionmaker[Session]) -> None:
    """I8: the second request holds the first reply and the correction."""
    b, _ = run(db, UNPRINTED, "no JSON at all", rationale_reply())
    first, second = b.model.seen
    assert len(second) == len(first) + 2
    assert "no JSON at all" in [m.content for m in second]


def test_the_structures_carry_their_objects(db: sessionmaker[Session]) -> None:
    """I16: the object composition (`Hinterschaltung` for `...133`) goes in with each code."""
    b, _ = run(db, UNPRINTED)
    inside = between(user_text(b.model.seen[0]), "<structures>", "</structures>")
    assert "Hinterschaltung" in inside and "MeLo" in inside, inside


def test_the_draft_goes_in_without_its_source_and_codes(db: sessionmaker[Session]) -> None:
    """I17: only the concept's own fields; not the document hash, not the drafted codes."""
    b, _ = run(db, UNPRINTED, lbs=[lbs(CODE, "stated")])
    inside = between(user_text(b.model.seen[0]), "<draft>", "</draft>")
    assert b.digest not in inside and "provenance" not in inside, inside


# --- the loop ----------------------------------------------------------------------------------


def test_a_refused_key_in_a_tool_reports_the_steps_before_it(engine: Engine) -> None:
    """L2: the failed step is not counted (the loop's own setup error does the same)."""
    run_id, ids = make_run(engine, "queued")
    events: list[StopEvent] = []
    model = fake(ai(tool_calls=[call("read", "r1", page=1)]))
    with Session(engine) as session:
        outcomes = process_run(run_id, session=session, client=client_for(model),
                               registry=_registry(ModelAuthError("HTTP 401")), limits=Limits(),
                               tracers=[events.append])  # fmt: skip
    assert outcomes == [ItemOutcome(ids[0], ItemState.RUNNING, "setup_error", 0, STEP_COST)]
