"""MKC-30.10: the review page's label form offers the draft's enum values from one file,
`frontend/src/lib/messkonzept-enums.json`. This test keeps that file equal to
`MesskonzeptDraft`'s schema (`mkc/extraction/draft.py`), so the lists can't drift."""

import json
from pathlib import Path
from typing import Any

from mkc.extraction.draft import MesskonzeptDraft

ENUMS = Path(__file__).resolve().parents[3] / "frontend" / "src" / "lib" / "messkonzept-enums.json"


def _enum(schema: dict[str, Any], model: str, field: str) -> list[str]:
    prop = schema["$defs"][model]["properties"][field]
    return list(prop["items"]["enum"] if "items" in prop else prop["enum"])


def test_the_form_enums_match_the_draft_schema() -> None:
    schema = MesskonzeptDraft.model_json_schema()
    enums = json.loads(ENUMS.read_text(encoding="utf-8"))
    assert enums["purpose"] == _enum(schema, "Meter", "purpose")
    assert enums["direction"] == _enum(schema, "Meter", "directions")
    assert list(enums["component_kind"]) == _enum(schema, "Component", "kind")
    assert all(isinstance(name, str) and name for name in enums["component_kind"].values())
    assert enums["formula_provenance"] == _enum(schema, "Formula", "provenance")
    assert enums["lbs_provenance"] == _enum(schema, "Lbs", "provenance")
