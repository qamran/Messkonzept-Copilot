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

import pytest
import yaml
from pydantic import Field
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
    # MKC-661: the printed rule beside the judge (the fixture gold does not print this code).
    assert written["calibration"] == {"status": "labelled", "labelled": 1, "agreed": 1,
                                      "share": 1.0, "printed_agreed": 0,
                                      "printed_share": 0.0}  # fmt: skip
    assert "1 of 1" in result.output
    assert "the printed rule (MKC-661) on 0" in result.output


def test_a_report_without_printed_gives_no_printed_agreement() -> None:
    """MKC-661: a judge report written before `printed` existed (v1) has no rule to score:
    `printed_agreed` and `printed_share` are None, not 0, until it is rebuilt."""
    from mkc.eval import e6_judge

    item = {"code": "9992000000133", "verdict": "follows", "as_fact": False, "reason": ""}
    report = {"concepts": [{"role": "infer_lbs", "key": "k:1", "status": "judged",
                            "systems": {"A": "m:x"}, "grades": {"m:x": [item]}}]}  # fmt: skip
    form = {"items": [{"id": e6_judge._item_id("k:1", "m:x", "9992000000133"),
                       "verdict": "follows"}]}  # fmt: skip
    found = e6_judge.agreement(form, report)
    assert (found["agreed"], found["share"]) == (1, 1.0)
    assert found["printed_agreed"] is None and found["printed_share"] is None


class SeeingJudge(Judge):
    """The pass tests' judge, for messages whose content is a list of blocks."""

    images: list[int] = Field(default_factory=list)

    def _generate(self, messages: list[Any], *args: Any, **kwargs: Any) -> Any:
        from langchain_core.messages import HumanMessage

        last = messages[-1]
        if isinstance(last.content, list):
            text = "".join(b.get("text", "") for b in last.content if b.get("type") == "text")
            self.images.append(sum(1 for b in last.content if b.get("type") == "image"))
            messages = [*messages[:-1], HumanMessage(text)]
        else:
            self.images.append(0)
        return super()._generate(messages, *args, **kwargs)


def test_extraction_gets_the_page_image_and_lbs_does_not(tmp_path: Path) -> None:
    from mkc.eval import e6_judge
    from mkc.models.types import Image

    png = e6_judge.page_image(PDF, 2, dpi=40)
    assert png is not None and png.media_type == "image/png"
    judge = SeeingJudge(responses=[ai("unused")], images=[])
    e6_judge.run_judge(
        reports(tmp_path), judge_client(judge), sources=lambda key: "Quelltext", gold=gold(),
        max_eur=5.0, images=lambda key: Image(media_type="image/png", data=png.data),
    )  # fmt: skip
    kinds = ["extraction" if "extraction" in p["task"] else "lbs" for p in judge.packets]
    assert "extraction" in kinds and "lbs" in kinds
    assert all((n == 1) == (k == "extraction") for n, k in zip(judge.images, kinds, strict=True))


def test_the_cap_counts_an_image_by_its_pixels(tmp_path: Path) -> None:
    from mkc.eval import e6_judge
    from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config
    from mkc.models.types import Message

    config = load_models_config(DEFAULT_MODELS_FILE)
    png = e6_judge.page_image(PDF, 2, dpi=40)
    assert png is not None
    cap = e6_judge._Cap(max_eur=5.0)
    plain = cap.bound(config, [Message(role="user", content="x")])
    seen = cap.bound(config, [Message(role="user", content="x", images=(png,))])
    width, height = e6_judge.image_size(png.data) or (0, 0)
    tokens = -(-width * height // 750)
    role = config.roles["e6_judge"]
    assert seen - plain == pytest.approx(config.cost_eur(role.provider, role.model, tokens, 0))
    assert tokens < len(png.data)  # cheaper than its bytes


def test_pdf_reader_falls_back_to_the_latest_when_the_golds_pdf_is_not_held() -> None:
    """In the eval Job only the PDF fetched there is held: a gold cut from an older edition
    reads the operator's latest instead of giving no source."""
    from mkc.eval import e6_judge

    held = {"blob:sha256:new": b"NEW", "blob:sha256:old": b"OLD"}

    def get(key: str) -> bytes:
        return held[key]

    latest = {"op": "new"}
    read = e6_judge.pdf_reader(get, lambda operator: latest.get(operator))
    assert read("op", "old") == b"OLD"
    assert read("op", "gone") == b"NEW"
    assert read("op", None) == b"NEW"
    assert read("other", "gone") is None
    held.pop("blob:sha256:new")
    assert read("op", None) is None
