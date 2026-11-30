"""MKC-25 mutation pass: rules of `mkc.extraction.vision_check` the acceptance tests left open.

- A read with a blank label or no meters is unreadable, also where the components alone
  would match (survivors V1, V2); `compare` itself gives three `no` for an unreadable read,
  it does not raise (V15); a text "None" is not a root meter's null (V11).
- `load_truth` refuses a sheet whose `concepts` is not a list, or an entry with other keys
  (V3, V4).
- The reply parser takes a plain ``` fence and JSON over several lines (V17, V18); a JSON list
  is unreadable and leaves no read (V19); the verdict carries the read (V32).
- Only Berlin entries are checked (V20); the image goes with a system message that calls it
  untrusted data (V24, AGENTS.md safety rules).
- The CLI refuses an unfilled sheet before it reads or fetches a PDF (V27), fetches with the
  operator's allow-list (V28), renders at `--dpi` (V31), and prints the cost of each call, the
  read and the table (V29, V30, V32).
"""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import SystemMessage

from mkc.models.client import ModelClient, Tracer
from tests.extraction.test_vision_check import (
    COMPONENTS,
    METERS,
    berlin_pdf,
    check,
    images_sent,
    make_client,
    reply_text,
    truth,
)
from tests.harness.test_loop import config
from tests.models.fakes import FakeChatModel, ai

SINGLE = [{"label": "Z1", "upstream": None}]


def verdict(t: dict[str, Any], r: Any) -> tuple[bool, bool, bool]:
    from mkc.extraction.vision_check import compare

    v = compare(t, r)
    return v.meters, v.upstream, v.components


# --- compare -----------------------------------------------------------------------------


def test_a_blank_label_is_unreadable_even_where_components_match() -> None:
    no_parts = truth(meters=SINGLE, components=[])
    assert verdict(no_parts, {"meters": [{"label": "  ", "upstream": None}], "components": []}) == (
        False,
        False,
        False,
    )


def test_no_meters_is_unreadable_even_where_components_match() -> None:
    no_parts = truth(meters=SINGLE, components=[])
    assert verdict(no_parts, {"meters": [], "components": []}) == (False, False, False)


def test_compare_gives_three_no_for_an_unreadable_read() -> None:
    assert verdict(truth(), {"meters": "Z1"}) == (False, False, False)


def test_the_text_none_is_not_a_root_meters_null() -> None:
    read = {"meters": [{"label": "Z1", "upstream": "None"}, METERS[1]], "components": COMPONENTS}
    assert verdict(truth(), read) == (True, False, True)


# --- load_truth --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "concepts: 3\n",
        'concepts:\n  - {operator: stromnetz-berlin, concept: "3", page: 4, meters: null}\n',
        'concepts:\n  - {operator: stromnetz-berlin, concept: "3", page: 4, meters: null,'
        " components: null, note: x}\n",
    ],
    ids=["not-a-list", "missing-key", "extra-key"],
)
def test_load_truth_refuses_a_bad_sheet(tmp_path: Path, text: str) -> None:
    from mkc.extraction.vision_check import load_truth

    sheet = tmp_path / "truth.yaml"
    sheet.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        load_truth(sheet)


# --- the reply and the check -------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "```\n" + reply_text() + "\n```",
        "```json\n" + json.dumps(json.loads(reply_text()), indent=2) + "\n```",
    ],
    ids=["plain-fence", "multi-line"],
)
def test_fenced_replies_are_read(text: str) -> None:
    model = FakeChatModel(responses=[ai(text)])
    ((_, v),) = check(make_client(model, []), berlin_pdf(), [truth("3", 4)])
    assert (v.meters, v.upstream, v.components) == (True, True, True)


def test_a_json_list_reply_is_unreadable_with_no_read() -> None:
    model = FakeChatModel(responses=[ai(json.dumps([json.loads(reply_text())]))])
    ((_, v),) = check(make_client(model, []), berlin_pdf(), [truth("3", 4)])
    assert (v.meters, v.upstream, v.components, v.read) == (False, False, False, None)


def test_the_verdict_carries_the_read() -> None:
    model = FakeChatModel(responses=[ai(reply_text())])
    ((_, v),) = check(make_client(model, []), berlin_pdf(), [truth("3", 4)])
    assert v.read == json.loads(reply_text())


def test_only_berlin_entries_are_checked() -> None:
    model = FakeChatModel(responses=[ai(reply_text())])
    with pytest.raises(ValueError):
        check(make_client(model, []), berlin_pdf(), [truth("3", 4, operator="sachsennetze")])
    assert model.seen == []


def test_the_image_goes_with_an_untrusted_data_system_message() -> None:
    model = FakeChatModel(responses=[ai(reply_text())])
    check(make_client(model, []), berlin_pdf(), [truth("3", 4)])
    first = model.seen[0][0]
    assert isinstance(first, SystemMessage)
    assert "untrusted" in str(first.content).lower()


# --- the CLI -----------------------------------------------------------------------------


def write_sheet(path: Path, filled: bool) -> Path:
    parts = (
        "    meters:\n      - {label: Z1, upstream: null}\n      - {label: Z2, upstream: Z1}\n"
        "    components:\n      - {kind: G, attached_to: Z2}\n      - {kind: WR, attached_to: Z2}\n"
        if filled
        else "    meters: null\n    components: null\n"
    )
    path.write_text(
        'concepts:\n  - operator: stromnetz-berlin\n    concept: "3"\n    page: 4\n' + parts,
        encoding="utf-8",
    )
    return path


def test_the_cli_refuses_an_unfilled_sheet_before_any_pdf(tmp_path: Path) -> None:
    from mkc.extraction.vision_check import main

    sheet = write_sheet(tmp_path / "truth.yaml", filled=False)
    with pytest.raises(ValueError):
        main(["--truth", str(sheet), "--pdf", str(tmp_path / "missing.pdf")])


class Got:
    def __init__(self, content: bytes) -> None:
        self.content = content


def test_the_cli_fetches_reads_and_prints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import mkc.extraction.fetch as fetch
    from mkc.extraction.operators import load_operators
    from mkc.extraction.render import render_region
    from mkc.extraction.segment import segment_berlin
    from mkc.extraction.vision_check import main

    pdf = berlin_pdf()
    gets: list[tuple[str, Any]] = []

    def http_get(url: str, **kw: Any) -> Got:
        gets.append((url, kw.get("allowed_hosts")))
        return Got(pdf)

    model = FakeChatModel(responses=[ai(reply_text())])

    def from_settings(cls: type, settings: Any, tracers: Sequence[Tracer] = ()) -> ModelClient:
        return ModelClient(config(), lambda *a: model, tracers=tracers)

    monkeypatch.setattr(fetch, "http_get", http_get)
    monkeypatch.setattr(ModelClient, "from_settings", classmethod(from_settings))
    sheet = write_sheet(tmp_path / "truth.yaml", filled=True)
    assert main(["--truth", str(sheet), "--dpi", "100"]) == 0

    berlin = load_operators()["stromnetz-berlin"]
    assert gets == [(berlin.url, berlin.allowed_hosts)]
    (region,) = [r for r in segment_berlin(pdf) if r.number_hint == "3"]
    assert images_sent(model.seen[0]) == [render_region(pdf, 4, region.bbox, 100).png]
    out = capsys.readouterr().out
    assert "EUR 0.000300" in out, out
    assert '"label": "Z2"' in out, out
    assert "| 3 | yes | yes | yes |" in out, out
