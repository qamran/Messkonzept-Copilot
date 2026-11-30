"""MKC-25: the coordinator's ruling of 30.11.2026 on labels (decision 86): inner spaces do not
count ("Z 1" = "Z1"), the label text does."""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from mkc.extraction.vision_check import compare
from mkc.models.client import ModelClient, Tracer
from tests.extraction.test_vision_check import berlin_pdf, reply_text
from tests.harness.test_loop import config
from tests.models.fakes import FakeChatModel, ai

TRUTH: dict[str, Any] = {
    "operator": "stromnetz-berlin",
    "concept": "4.2",
    "page": 19,
    "meters": [{"label": "Z1", "upstream": None}, {"label": "Z2a", "upstream": "Z1"}],
    "components": [{"kind": "WR", "attached_to": "Z2a"}],
}


def test_inner_spaces_in_labels_do_not_count() -> None:
    read = {
        "meters": [{"label": "Z 1", "upstream": None}, {"label": "Z 2a", "upstream": "Z 1"}],
        "components": [{"kind": "WR", "attached_to": "Z 2 a"}],
    }
    v = compare(TRUTH, read)
    assert (v.meters, v.upstream, v.components) == (True, True, True)


def test_the_label_text_still_counts() -> None:
    read = {
        "meters": [{"label": "Z 1", "upstream": None}, {"label": "Z 2b", "upstream": "Z 1"}],
        "components": [{"kind": "WR", "attached_to": "Z 2b"}],
    }
    v = compare(TRUTH, read)
    assert (v.meters, v.upstream, v.components) == (False, False, False)


# --- survivor V8 (the coordinator, 30.11.2026): a filled but malformed truth entry is refused
# by the CLI before any model call, so a typo in the sheet never costs a paid call -----------

FILLED_OK = (
    "    meters:\n      - {label: Z1, upstream: null}\n      - {label: Z2, upstream: Z1}\n"
    "    components:\n      - {kind: G, attached_to: Z2}\n"
)


@pytest.mark.parametrize(
    ("head", "parts"),
    [
        ("    page: 4\n", "    meters:\n      - {upstream: null}\n    components: []\n"),
        ("    page: 4\n", "    meters:\n      - {label: Z1, upsteam: null}\n    components: []\n"),
        (
            "    page: 4\n",
            "    meters:\n      - {label: Z1, upstream: null}\n"
            "    components:\n      - {kind: PV, attached_to: Z1}\n",
        ),
        (
            "    page: 4\n",
            "    meters:\n      - {label: Z1, upstream: null}\n"
            "    components:\n      - {kind: G}\n",
        ),
        ('    page: "4"\n', FILLED_OK),
    ],
    ids=["meter-without-label", "typo-key", "unknown-kind", "no-attached-to", "page-as-text"],
)
def test_the_cli_refuses_a_malformed_entry_before_any_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, head: str, parts: str
) -> None:
    from mkc.extraction.vision_check import main

    model = FakeChatModel(responses=[ai(reply_text())])

    def from_settings(cls: type, settings: Any, tracers: Sequence[Tracer] = ()) -> ModelClient:
        return ModelClient(config(), lambda *a: model, tracers=tracers)

    monkeypatch.setattr(ModelClient, "from_settings", classmethod(from_settings))
    pdf = tmp_path / "berlin.pdf"
    pdf.write_bytes(berlin_pdf())
    sheet = tmp_path / "truth.yaml"
    sheet.write_text(
        'concepts:\n  - operator: stromnetz-berlin\n    concept: "3"\n' + head + parts,
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        main(["--truth", str(sheet), "--pdf", str(pdf), "--dpi", "100"])
    assert model.seen == [], "a malformed truth entry must not cost a model call"
