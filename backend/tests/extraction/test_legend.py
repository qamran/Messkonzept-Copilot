"""MKC-26: the operator's legend ("Bezeichnungen"), extracted by code once per document.

Pinned interface (module `mkc.extraction.legend`; internals are the development agent's):

    LegendEntry: pydantic model, `wording: str` (as printed), `kind: "meter" | "device"`,
        `code: str | None` (our code: a `Purpose` for a meter, a `ComponentKind` for a
        device; None when we have none).
    Legend: pydantic model, `entries: dict[str, LegendEntry]` keyed by the label as printed,
        `page: int | None` (the legend's page; None when the document has none). It survives
        a JSON round trip (it is cached by document hash).
    extract_legend(pdf: bytes) -> Legend: code only (pdfplumber), no model call (ruling 2).

Rules (ticket scope and rulings 2 and 10): a label whose wording names a "Messeinrichtung" is a
meter, anything else is a device; a document with no legend page gives an empty legend whose
page is None (its labels are then reported as missing, never guessed).
"""

from typing import get_args

import pytest

from mkc.extraction.draft import ComponentKind, Purpose
from tests.extraction.conftest import A4, Text, layout_pdf
from tests.extraction.diagrams import LEGEND, LEGEND_PAGE, catalogue_pdf


def legend_of(pdf: bytes):  # type: ignore[no-untyped-def]
    from mkc.extraction.legend import extract_legend

    return extract_legend(pdf)


def test_every_label_of_the_legend_page_is_read_with_its_wording() -> None:
    legend = legend_of(catalogue_pdf())
    assert legend.page == LEGEND_PAGE
    for label, wording in LEGEND:
        if label == "LBS":
            continue  # the LBS line is not a meter or a device (assumption 6)
        assert label in legend.entries, label
        assert legend.entries[label].wording == wording
    expected = {label for label, _ in LEGEND} - {"LBS"}
    assert set(legend.entries) - {"LBS"} == expected, "no prose line becomes an entry"


@pytest.mark.parametrize("label", ["Z1", "Z2", "Z3", "vZ", "Zsv", "Z", "ZQ"])
def test_a_messeinrichtung_is_a_meter(label: str) -> None:
    assert legend_of(catalogue_pdf()).entries[label].kind == "meter"


@pytest.mark.parametrize("label", ["S", "SE", "SV", "G", "B"])
def test_anything_else_is_a_device_with_its_component_code(label: str) -> None:
    entry = legend_of(catalogue_pdf()).entries[label]
    assert entry.kind == "device"
    assert entry.code == label
    assert entry.code in get_args(ComponentKind)


@pytest.mark.parametrize(
    ("label", "purpose"), [("Z1", "Zweirichtung"), ("Z2", "Erzeugung"), ("Z3", "Abgrenzung")]
)
def test_meter_labels_map_to_our_purposes(label: str, purpose: str) -> None:
    assert legend_of(catalogue_pdf()).entries[label].code == purpose


def test_every_code_is_one_of_ours_or_none() -> None:
    for label, entry in legend_of(catalogue_pdf()).entries.items():
        allowed = get_args(Purpose) if entry.kind == "meter" else get_args(ComponentKind)
        assert entry.code is None or entry.code in allowed, (label, entry.code)


def test_a_label_whose_wording_has_no_code_of_ours_keeps_code_none() -> None:
    """Not guessed: `ZQ` ("fuer Sonderzwecke") matches no purpose, so its code is None and
    `read_diagram` reports it (ruling 10)."""
    assert legend_of(catalogue_pdf()).entries["ZQ"].code is None


def test_no_legend_page_gives_an_empty_legend_marked_as_none() -> None:
    legend = legend_of(catalogue_pdf(legend=None))
    assert legend.entries == {}
    assert legend.page is None


def test_a_page_that_only_mentions_bezeichnungen_in_prose_is_not_a_legend() -> None:
    pdf = layout_pdf(
        [
            [
                Text(72, 72, "Die Bezeichnungen der Zaehler folgen der Norm.", 10),
                Text(72, 90, "Z1 wird oben links gezeigt.", 10),
            ]
        ],
        A4,
    )
    assert legend_of(pdf).entries == {}


def test_the_legend_survives_a_json_round_trip() -> None:
    from mkc.extraction.legend import Legend

    legend = legend_of(catalogue_pdf())
    assert Legend.model_validate(legend.model_dump(mode="json")) == legend


def test_extracting_the_legend_makes_no_model_call(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.models.client import ModelClient

    def no_call(*args: object, **kwargs: object) -> None:
        raise AssertionError("extract_legend must not call a model (ruling 2)")

    for method in ("chat", "chat_with_tools", "vision", "chat_structured"):
        monkeypatch.setattr(ModelClient, method, no_call)
    assert legend_of(catalogue_pdf()).entries
