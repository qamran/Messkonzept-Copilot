"""MKC-26 ruling 10: close the `Summenzähler` schema gap.

MKC-24's gold batch 1 left Berlin concept 6 out: the model gave a meter the purpose
`Summenzähler`, which `MesskonzeptDraft` lacked. The ticket closes it: the purpose is in
`Purpose`, in the exported JSON schema and in design section 7's purpose list. The exact
value `Summenzähler` is assumption 9 (the word the model used, so the gold draft validates).
`tests/extraction/drafts.py::PURPOSES` lists it too, so `test_draft_model.py` checks a draft
with it.
"""

import json
from pathlib import Path
from typing import get_args

from mkc.extraction.draft import SCHEMA_FILE, MesskonzeptDraft, Purpose
from tests.extraction.drafts import PURPOSES, valid_draft

REPO = Path(__file__).resolve().parents[3]
DESIGN = REPO / "docs" / "superpowers" / "specs" / "241120261330-messkonzept-copilot-design.md"
SUMMEN = "Summenzähler"


def test_the_purpose_is_in_the_model() -> None:
    assert SUMMEN in get_args(Purpose)
    draft = valid_draft()
    draft["meters"][0]["purpose"] = SUMMEN
    assert MesskonzeptDraft.model_validate(draft).meters[0].purpose == SUMMEN


def test_the_test_list_matches_the_model() -> None:
    assert set(PURPOSES) == set(get_args(Purpose))


def test_the_exported_schema_has_it() -> None:
    schema = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
    assert SUMMEN in json.dumps(schema, ensure_ascii=False)


def test_design_section_7_lists_every_purpose() -> None:
    text = DESIGN.read_text(encoding="utf-8")
    section = text.split("## 7. Data model", 1)[1].split("\n## 8.", 1)[0]
    (line,) = [ln for ln in section.splitlines() if "`meters[]`" in ln]
    for purpose in get_args(Purpose):
        assert purpose in line, purpose
