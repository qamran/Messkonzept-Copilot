"""MKC-667 P2 (issue #667; the prompt critique of 10.12.2026, P2, and the Fable rulings 319 and
320, the judge lines): the E6 judge grades an extraction against the extractor's contract.

Pinned interface (the test agent, 10.12.2026; lane file `handoff/lane-v-next.md`):

- `build_messages(role, systems, outputs, context, prompt, *, meter_table=None)`: the five
  positional arguments of MKC-661 stay; `meter_table` is keyword-only.
- Task `extraction` (role `extract_vision`): the `outputs` tag shows each system's draft
  without `operator` and with `source` reduced to `{"page": <n>}` (no `source.document`);
  every other field as the system wrote it. The caller's `outputs` are not changed.
- Task `extraction`: the user message holds a `meter_table` tag, the JSON list of the rows
  passed in `meter_table`, as given (`[]` when None). The caller picks the concept's rows;
  `build_messages` does not filter them. LBS requests have no `meter_table` tag; extraction
  requests still have no `structures` tag (MKC-661).
- `e6_judge.meter_tables(gold, pdf_of) -> Callable[[str], list[dict]]`, beside
  `page_sources`: for a gold key `<operator>:<number>`, the rows of
  `extract_tables(<the gold's PDF>, "meter_tech")` whose `concepts` hold `<number>`, each
  `Row.model_dump(mode="json")` (so with `bands`, MKC-655); `[]` when the PDF is missing.
  The PDF is found as `page_sources` finds it (`pdf_of(operator_id, gold source.document)`).
- `run_judge(..., tables=None)`: a keyword `tables(key) -> rows`; each extraction call sends
  `tables(key)` as its `meter_table` (`[]` without `tables`). `mkc eval e6-judge` passes
  `tables=e6_judge.meter_tables(gold, pdf_of)`.
- The System part of the resolved `e6_judge` prompt holds the P2 lines and the judge lines of
  rulings 319 and 320, names the `meter_table` tag without angle brackets, and no longer says
  "a value you cannot check against it is `invented`, not `correct`". Whether this is
  `e6_judge.v2` changed in place or a new `e6_judge.v3` is not pinned here (the critique says
  v2; MKC-661 took v2 for the LBS rubric): the coordinator's call.
"""

import copy
import json
import re
from pathlib import Path
from typing import Any

import pytest

from mkc.eval import e6_judge
from mkc.models.prompt_catalog import BY_ID, SYSTEM
from tests.eval.test_e6_cli import bench  # noqa: F401 (the fixture)
from tests.eval.test_e6_judge_pass import Judge, judged
from tests.models.fakes import ai

TAG = re.compile(r"<(\w+)>(.*?)</\1>", re.S)
SOL, LUNA = "openrouter:openai/gpt-6-sol", "openrouter:openai/gpt-6-luna"
HASH = "sha256:" + "4e12c90f" * 8

ROWS = [
    {
        "kind": "meter_tech", "page": 5, "concepts": ["11.1"], "code": None,
        "label": "Bezugsmessung, Einspeisemessung (Z1 o. Zsv), Abgrenzungsmessung (Z3)",
        "cells": ["ME 60 A dt 15", "ME 100 A dt 15", "ME (Wandler) dt 15"],
        "bands": ["bis 30 kVA", "> 30 bis 55 kVA", "> 55 kVA"],
    },
    {
        "kind": "meter_tech", "page": 5, "concepts": ["11.1"], "code": None,
        "label": "Erzeugungsmessung (Z2)",
        "cells": ["2RZ 60 A", "2RZ 100A", "2RZ (Wandler)"],
        "bands": ["bis 30 kVA", "> 30 bis 55 kVA", "> 55 kVA"],
    },
]  # fmt: skip
"""The meter-tech rows of one concept, as `extract_tables` returns them (with `bands`)."""

RULES = [
    # P2 (the critique)
    "Do not grade `operator` or `source.document`: they are keys of the system, not content"
    " of the page.",
    "consumer arrows (Verbrauchseinrichtungen) and the ownership boundary are not components",
    "`attached_to` is the nearest meter between the component and the grid, not the device it"
    " hangs on",
    "`lbs[].condition` and `lbs[].rationale` are added from the Codeliste: grade only the code"
    " and its provenance.",
    "`invented` is only for a value that appears in none of the sources.",
    # decision 320 (ruling 2, the judge line)
    "`meters[].types` come from the catalogue's meter table, given in the `meter_table` tag:"
    " grade them against that tag, not against the page.",
    "is that same table fact. A draft that does not record it from the diagram is right.",
    "Empty `types` are a fault only when the `meter_table` tag holds a row for this concept and"
    " this meter.",
    "Such a label in `formulas` or `components` is a fault.",
]


def _draft(operator: str, document: str, title: str) -> dict[str, Any]:
    return {
        "operator": operator,
        "number": "11.1",
        "title": title,
        "meters": [{"label": "Z1", "purpose": "Zweirichtung", "types": []}],
        "formulas": [],
        "source": {"document": document, "page": 32},
    }


OUTPUTS = {
    SOL: _draft("stromnetz-berlin", HASH, "Erzeugungsanlage mit Speicher"),
    LUNA: _draft("Stromnetz Berlin", "dummy", "Erzeugungsanlage"),
}


def _extraction(**kwargs: Any) -> dict[str, str]:
    prompt = BY_ID["e6_judge"].load()
    messages = e6_judge.build_messages(
        "extract_vision", {"A": SOL, "B": LUNA}, OUTPUTS, "Quelltext", prompt, **kwargs
    )
    return dict(TAG.findall(messages[-1].content))


def _flat(text: str) -> str:
    return " ".join(text.split())


# --- build_messages: what is graded ---------------------------------------------------------


def test_the_graded_drafts_hold_no_operator_and_no_source_document() -> None:
    before = copy.deepcopy(OUTPUTS)
    shown = json.loads(_extraction(meter_table=ROWS)["outputs"])
    assert set(shown) == {"A", "B"}
    for letter, model in (("A", SOL), ("B", LUNA)):
        draft = shown[letter]
        assert "operator" not in draft, draft
        assert draft["source"] == {"page": 32}, draft
        rest = {k: v for k, v in OUTPUTS[model].items() if k not in {"operator", "source"}}
        assert {k: v for k, v in draft.items() if k != "source"} == rest
    assert before == OUTPUTS, "the caller's outputs are not changed"


def test_the_extraction_request_carries_the_meter_table() -> None:
    tags = _extraction(meter_table=ROWS)
    assert "meter_table" in tags, "no meter_table tag in the extraction request"
    shown = json.loads(tags["meter_table"])
    assert shown == ROWS
    assert all(row["bands"] for row in shown), "the rows keep their bands"
    assert "structures" not in tags


def test_without_rows_the_meter_table_is_empty() -> None:
    tags = _extraction()
    assert json.loads(tags.get("meter_table", "null")) == []


def test_an_lbs_request_has_no_meter_table() -> None:
    prompt = BY_ID["e6_judge"].load()
    facts = {"number": "11.1", "meters": [{"label": "Z1"}]}
    outputs = {SOL: {"facts": facts, "codes": []}}
    messages = e6_judge.build_messages("infer_lbs", {"A": SOL}, outputs, facts, prompt)
    assert "meter_table" not in dict(TAG.findall(messages[-1].content))


# --- the rubric ------------------------------------------------------------------------------


@pytest.mark.parametrize("rule", RULES)
def test_the_extraction_rubric_states_the_contract(rule: str) -> None:
    system = _flat(BY_ID["e6_judge"].load().part(SYSTEM))
    assert _flat(rule) in system


def test_the_rubric_names_the_tag_and_drops_the_old_invented_rule() -> None:
    system = _flat(BY_ID["e6_judge"].load().part(SYSTEM))
    assert "`meter_table`" in system and "<meter_table>" not in system
    assert "a value you cannot check against it is `invented`, not `correct`" not in system
    assert "Grade whether the code fits the facts." in system, "MKC-661's LBS rubric stays"


# --- the judge pass and the CLI --------------------------------------------------------------


def test_the_judge_pass_sends_each_concepts_meter_table(tmp_path: Path) -> None:
    judge = Judge(responses=[ai("unused")])

    def tables(key: str) -> list[dict[str, Any]]:
        return [{**ROWS[0], "concepts": [key.partition(":")[2]]}]

    judged(tmp_path, judge, tables=tables)
    extraction = [p for p in judge.packets if "extraction" in p["task"]]
    assert extraction
    numbers = set()
    for packet in extraction:
        rows = json.loads(dict(TAG.findall(packet["text"]))["meter_table"])
        assert len(rows) == 1 and rows[0]["bands"] == ROWS[0]["bands"]
        numbers.add(rows[0]["concepts"][0])
        for draft in packet["outputs"].values():
            assert "operator" not in draft
            assert "document" not in (draft.get("source") or {})
    assert len(numbers) == len(extraction), "each concept gets its own rows"


def test_meter_tables_reads_the_concepts_rows_with_their_bands() -> None:
    from tests.extraction.synthetic import METER_BANDS, meter_tech_pdf

    pdf = meter_tech_pdf()
    seen: list[tuple[str, str | None]] = []

    def pdf_of(operator_id: str, digest: str | None) -> bytes | None:
        seen.append((operator_id, digest))
        return pdf if operator_id == "stromnetz-berlin" else None

    gold = {
        "stromnetz-berlin:6.1": {"source": {"document": "d1", "page": 5}},
        "other-netz:6.1": {"source": {"document": "d2", "page": 5}},
    }
    tables = e6_judge.meter_tables(gold, pdf_of)  # type: ignore[attr-defined]
    rows = tables("stromnetz-berlin:6.1")
    assert [r["label"] for r in rows] == ["Bezugsmessung (Z1)", "Erzeugungsmessung (Z2)"]
    assert all(r["concepts"] == ["6.1"] for r in rows)
    assert all(r["bands"] == [b[0] for b in METER_BANDS[1:]] for r in rows)
    assert ("stromnetz-berlin", "d1") in seen
    assert tables("other-netz:6.1") == [], "no PDF: no rows"


def test_the_cli_sends_the_meter_tables(bench: dict[str, Any]) -> None:  # noqa: F811
    """`mkc eval e6-judge` builds `meter_tables(gold, pdf_of)` and hands it to `run_judge` as
    `tables` (the bench's gold has no PDF page, so the pass itself makes no extraction call)."""
    from typer.testing import CliRunner

    from mkc.cli import app
    from tests.eval.test_e6_cli import e6

    result = e6(bench)
    assert result.exit_code == 0, result.output
    (e6_json,) = bench["out"].glob("*-e6.json")
    report = json.loads(e6_json.read_text(encoding="utf-8"))
    report["cases"] = [c for c in report["cases"] if not c["model"].startswith("anthropic")]
    e6_json.write_text(json.dumps(report), encoding="utf-8")
    judge = Judge(responses=[ai("unused")])
    monkeypatch = bench["monkeypatch"]
    monkeypatch.setattr("mkc.models.providers.make_factory", lambda s: lambda p, m, t: judge)

    def tables(key: str) -> list[dict[str, Any]]:
        return ROWS

    built: list[Any] = []

    def meter_tables(gold: Any, pdf_of: Any) -> Any:
        built.append((gold, pdf_of))
        return tables

    real = e6_judge.run_judge
    passed: list[Any] = []

    def run_judge(*args: Any, **kwargs: Any) -> Any:
        passed.append(kwargs.get("tables"))
        return real(*args, **kwargs)

    monkeypatch.setattr("mkc.eval.e6_judge.meter_tables", meter_tables, raising=False)
    monkeypatch.setattr("mkc.eval.e6_judge.run_judge", run_judge)
    out = bench["tmp"] / "judged"
    args = ["eval", "e6-judge", "--report", str(e6_json), "--out", str(out), "--max-eur", "5"]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert len(built) == 1 and callable(built[0][1]), "meter_tables(gold, pdf_of), once"
    assert passed == [tables], "run_judge gets the meter tables as `tables`"
