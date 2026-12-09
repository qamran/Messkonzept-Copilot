"""MKC-572.4: gap tests from the mutation pass on the LBS inference and validation
(`mkc.extraction.infer`, `mkc.extraction.validate`).

Each test kills a mutant that survived the existing tests (named in its docstring). No
database and no model: `infer_lbs` gets a stub client with a fixed reply.
"""

import json
from dataclasses import dataclass, field
from typing import Any, cast

from mkc.extraction.draft import MesskonzeptDraft
from mkc.extraction.infer import infer_lbs, parse_reply
from mkc.extraction.validate import fitting, topology_warnings
from mkc.models.client import ModelClient
from mkc.reference.lbs import load_lbs
from tests.extraction.validation import CODE, CONSUMPTION, draft, lbs, rationale, rationale_reply


@dataclass
class _Usage:
    cost_eur: float = 0.0


@dataclass
class _Reply:
    text: str
    usage: _Usage = field(default_factory=_Usage)


class _Client:
    """`ModelClient.chat` with one fixed reply."""

    def __init__(self, text: str) -> None:
        self.text = text

    def prompt(self, prompt_id: str) -> Any:
        from mkc.models.prompt_catalog import default_prompt

        return default_prompt(prompt_id)

    def chat(self, role: str, messages: Any, *, scope: Any = None, **_: Any) -> _Reply:
        return _Reply(self.text)


def test_every_candidate_comes_back_with_its_own_rationale() -> None:
    """L9 (only the first structure returned): with two candidates, both come back, each with
    the rationale the reply wrote for it and provenance `inferred`."""
    structures = load_lbs()[:2]
    codes = [s.code for s in structures]
    client = cast(ModelClient, _Client(rationale_reply(codes)))
    concept = MesskonzeptDraft.model_validate(draft("d" * 64))

    found, warnings = infer_lbs(client, concept, structures, scope=None, charge=lambda _: None)

    assert warnings == []
    assert [c.code for c in found] == codes
    assert [c.rationale for c in found] == [rationale(code) for code in codes]
    assert {c.provenance for c in found} == {"inferred"}


def test_a_code_the_candidates_do_not_hold_is_dropped_from_the_reply() -> None:
    """L1 (the `code not in codes` filter dropped): a code the model adds is not read."""
    reply = rationale_reply(["A", "INVENTED"])

    assert set(parse_reply(reply, ["A"])) == {"A"}


def test_a_blank_condition_is_none_and_a_condition_is_stripped() -> None:
    """L7 (the condition kept as written): a blank condition is no condition, and a written one
    loses its surrounding spaces."""
    reply = json.dumps({"candidates": [
        {"code": "A", "condition": "   ", "rationale": "r"},
        {"code": "B", "condition": "  mit Speicher ", "rationale": "r"},
    ]})  # fmt: skip

    read = parse_reply(reply, ["A", "B"])

    assert read["A"] == (None, "r")
    assert read["B"] == ("mit Speicher", "r")


def test_an_inferred_code_that_fits_does_not_hide_a_stated_code_that_does_not() -> None:
    """L14 (rule (d) reads every code, not only the stated ones): the topology warning is
    about the operator's stated codes; a fitting inferred code must not silence it."""
    structures = {s.code: s for s in load_lbs()}
    concept = MesskonzeptDraft.model_validate(
        draft("d" * 64, codes=[lbs(CONSUMPTION), lbs(CODE, provenance="inferred")])
    )
    assert fitting(concept, structures[CODE])
    assert not fitting(concept, structures[CONSUMPTION])

    [warning] = topology_warnings(concept, structures)

    assert warning["code"] == "topology_lbs_mismatch"
    assert warning["lbs"] == [CONSUMPTION]
