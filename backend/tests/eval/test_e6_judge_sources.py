"""MKC-620: the judge's source text, and the calibration scored with no model call.

- `page_sources` reads the PDF the gold was cut from (`source.document`, its digest) and its
  1-based `source.page`; without a digest it asks for the operator's latest document.
- An extraction concept whose source text is empty is not sent to the judge (a paid call that
  could only grade every field `invented`): its status is `no_source`.
- `mkc eval e6-calibration --labels <form> --judge-report <json>` scores a filled form against
  a judge report already written, with no model call (the pod's files are gone by the morning).
"""

import json
from pathlib import Path
from typing import Any

import yaml
from typer.testing import CliRunner

from mkc.cli import app
from tests.eval.e6_fixtures import gold
from tests.eval.test_e6_judge_pass import Judge, judge_client, reports
from tests.extraction.conftest import make_pdf
from tests.models.fakes import ai

PDF = make_pdf([["Seite eins"], ["Messkonzept 5.1 Zaehler Z1", "Erzeugung mit Speicher"]])


def test_page_sources_reads_the_golds_own_document_and_page() -> None:
    from mkc.eval import e6_judge

    asked: list[tuple[str, str | None]] = []

    def pdf_of(operator: str, digest: str | None) -> bytes | None:
        asked.append((operator, digest))
        return PDF

    found = {"op:5.1": {"source": {"document": "abc", "page": 2}}}
    text = e6_judge.page_sources(found, pdf_of)("op:5.1")
    assert "Messkonzept 5.1" in text and "Seite eins" not in text
    assert asked == [("op", "abc")]


def test_page_sources_without_a_digest_or_page() -> None:
    from mkc.eval import e6_judge

    asked: list[tuple[str, str | None]] = []

    def pdf_of(operator: str, digest: str | None) -> bytes | None:
        asked.append((operator, digest))
        return PDF

    found = {"op:1": {"source": {"page": 1}}, "op:2": {"source": {"page": 9}}, "op:3": {}}
    sources = e6_judge.page_sources(found, pdf_of)
    assert "Seite eins" in sources("op:1")
    assert asked[0] == ("op", None)
    assert sources("op:2") == ""  # no such page
    assert sources("op:3") == ""  # no page in the gold


def test_an_empty_source_is_not_sent(tmp_path: Path) -> None:
    from mkc.eval import e6_judge

    judge = Judge(responses=[ai("unused")])
    report = e6_judge.run_judge(
        reports(tmp_path), judge_client(judge), sources=lambda key: "  ", gold=gold(),
        max_eur=5.0,
    )  # fmt: skip
    extraction = [c for c in report["concepts"] if c["role"] == "extract_vision"]
    assert extraction and all(c["status"] == "no_source" for c in extraction)
    assert all("extraction" not in p["task"] for p in judge.packets)
    assert any("lbs" in p["task"] for p in judge.packets)


def test_the_labels_are_scored_without_a_model_call(tmp_path: Path) -> None:
    from mkc.eval import e6_judge

    judge = Judge(responses=[ai("unused")])  # the fake grades every reason `follows`
    loaded = reports(tmp_path)
    report = e6_judge.run_judge(
        loaded, judge_client(judge), sources=lambda key: "Quelltext", gold=gold(), max_eur=5.0
    )
    form = e6_judge.calibration_form(loaded, per_concept=2)
    form["items"][0]["verdict"] = "follows"
    labels = tmp_path / "form.yaml"
    labels.write_text(yaml.safe_dump(form, sort_keys=False), encoding="utf-8")
    judge_json = tmp_path / "judge.json"
    judge_json.write_text(json.dumps(report), encoding="utf-8")
    result = CliRunner().invoke(app, ["eval", "e6-calibration", "--labels", str(labels),
                                      "--judge-report", str(judge_json)])  # fmt: skip
    assert result.exit_code == 0, result.output
    written: dict[str, Any] = json.loads(judge_json.read_text(encoding="utf-8"))
    assert written["calibration"] == {"status": "labelled", "labelled": 1, "agreed": 1,
                                      "share": 1.0}  # fmt: skip
    assert "1 of 1" in result.output
