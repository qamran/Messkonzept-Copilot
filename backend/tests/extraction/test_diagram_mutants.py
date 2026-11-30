"""MKC-26 mutation pass (test agent): tests that kill the `diagram.py`, `with_vision` and
settings survivors, on the pure functions (`parse_reply`, `check`). No database.
"""

import json
from typing import Any

from mkc.config import Settings
from mkc.extraction.diagram import check, parse_reply
from mkc.extraction.legend import Legend, LegendEntry
from tests.extraction.diagrams import Z1, device, meter, reading

LEGEND = Legend(
    entries={
        "Z1": LegendEntry(wording="Messeinrichtungen zur Erfassung", kind="meter", code="Bezug"),
        "G": LegendEntry(wording="Generator (Erzeugungsanlage)", kind="device", code="G"),
    },
    page=3,
)


def codes(findings: list[dict[str, Any]]) -> list[str]:
    return [f["code"] for f in findings]


def test_d26_d27_d36_labels_lose_inner_spaces() -> None:
    reply = json.dumps(
        {
            "meters": [
                meter("Z 1", "Zweirichtung", ["Bezug"], None),
                meter("Z 2", "Erzeugung", ["Einspeisung"], "Z 1"),
            ],
            "components": [device("G", "Z 2", label="G")],
        }
    )
    read = parse_reply(reply)
    assert [m.label for m in read.meters] == ["Z1", "Z2"]
    assert read.meters[1].upstream == "Z1"
    assert read.components[0].attached_to == "Z2"


def test_d28_a_fenced_json_reply_is_read() -> None:
    read = parse_reply("```json\n" + reading() + "\n```")
    assert {m.label for m in read.meters} == {"Z1", "Z2"}


def test_d17_a_labelled_component_is_not_cross_checked() -> None:
    """A `G` box from the legend needs no word on the page; only unlabelled symbols do."""
    read = parse_reply(reading(meters=[Z1], components=[device("G", "Z1", label="G")]))
    lines = ["12 Verbrauch mit einer Messlokation", "Z 1", "G"]
    assert "symbol_unmatched" not in codes(check(read, LEGEND, lines, []))


def test_d18_the_markers_own_footnote_decides_not_the_title() -> None:
    """Berlin p. 22: the title names "Wechselrichter", but footnote `*2)` is about storage."""
    note = "*2) Der Anschluss von Speichern ist auch im Verbrauchspfad moeglich"
    lines = ["5.1 Ueberschusseinspeisung (gemeinsamer Wechselrichter)", "Z 1", "*2", note]
    read = parse_reply(reading(meters=[Z1], components=[device("WR", "Z1", marker="*2")]))
    assert "symbol_unmatched" in codes(check(read, LEGEND, lines, [note]))


def test_d37_an_unlabelled_controllable_consumer_is_matched_by_its_word() -> None:
    lines = ["11 Steuerbare Verbrauchseinrichtung nach Paragraf 14a EnWG", "Z 1"]
    read = parse_reply(reading(meters=[Z1], components=[device("SV", "Z1")]))
    assert "symbol_unmatched" not in codes(check(read, LEGEND, lines, []))


def test_o14_with_vision_keeps_the_render_caps() -> None:
    """The runner adds the run's client with `with_vision`; the caps set on the
    `DocumentOps` must survive the copy."""
    from mkc.extraction.operations import DocumentOps
    from tests.extraction.conftest import MemoryStore
    from tests.extraction.diagrams import vision_client, vision_model

    ops = DocumentOps(None, MemoryStore(), render_max_dpi=150, render_max_pixels=50_000)  # type: ignore[arg-type]
    copy = ops.with_vision(vision_client(vision_model(), []))
    assert (copy.render_max_dpi, copy.render_max_pixels) == (150, 50_000)
    assert copy.vision is not None


def test_f1_the_default_pixel_cap_is_12_megapixels() -> None:
    """PR #225 finding 7: 12 MP holds an A4 page at 300 dpi (8.7 MP)."""
    assert Settings.model_fields["render_max_pixels"].default == 12_000_000
