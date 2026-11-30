"""MKC-26 mutation pass (test agent): tests that kill the legend survivors.

Each test names the survivor it kills (`handoff/lane-a.md`, "Mutation pass (MKC-26)"). The
real-style wording uses umlauts as the Berlin and SachsenNetze catalogues print them (`für`,
`Verbräuchen`, `Zähler`); the synthetic catalogue elsewhere is ASCII.
"""

from mkc.extraction.legend import Legend, extract_legend
from tests.extraction.conftest import A4, Text, layout_pdf
from tests.extraction.diagrams import LEGEND, catalogue_pdf, legend_page

ROW = 13.0


def legend_pdf(entries: list[tuple[str, str]], after: list[Text] | None = None) -> bytes:
    return layout_pdf(
        [[Text(72, 72, "Deckblatt", 14)], [*legend_page(entries), *(after or [])]], A4
    )


def test_l1_a_prose_line_that_starts_with_the_heading_word_is_no_heading() -> None:
    page = [
        Text(56.6, 290, "Bezeichnungen der Zaehler folgen dieser Liste", 12),
        Text(56.6, 320, "Z1", 10.6),
        Text(85.0, 320, "Messeinrichtungen zur Erfassung der Erzeugung", 10.6),
    ]
    assert extract_legend(layout_pdf([page], A4)) == Legend()


def test_l6_a_heading_with_no_labels_gives_no_page() -> None:
    page = [
        Text(56.6, 290, "Bezeichnungen", 12),
        Text(56.6, 320, "Die Zaehler werden im Text beschrieben und nicht gekennzeichnet.", 10.6),
    ]
    legend = extract_legend(layout_pdf([page], A4))
    assert legend.entries == {}
    assert legend.page is None


def test_l11_a_label_shaped_word_ending_a_prose_line_is_no_label() -> None:
    page = [
        Text(56.6, 290, "Bezeichnungen", 12),
        Text(56.6, 320, "Gekennzeichnet werden die Zaehler wie Z1", 10.6),
        Text(56.6, 347, "Z1", 10.6),
        Text(85.0, 347, "Messeinrichtungen zur Erfassung der Einspeisung/Entnahme", 10.6),
        Text(56.6, 360, "G", 10.6),
        Text(85.0, 360, "Generator (Erzeugungsanlage)", 10.6),
    ]
    entry = extract_legend(layout_pdf([page], A4)).entries["Z1"]
    assert entry.wording == "Messeinrichtungen zur Erfassung der Einspeisung/Entnahme"


def test_l12_the_lbs_line_is_no_entry() -> None:
    assert "LBS" not in extract_legend(catalogue_pdf()).entries


REAL_STYLE = [
    ("Z1", "Messeinrichtungen zur Erfassung der Einspeisung/Entnahme"),
    ("Zsv", "Messeinrichtungen für steuerbare Verbrauchseinrichtung"),
    ("Z", "Messeinrichtungen zur Erfassung von sonstigen Verbräuchen"),
    ("ZS", "Zähler der Summenmessung"),
    ("G", "Generator (Erzeugungsanlage)"),
]


def test_l22_umlaut_wording_is_folded() -> None:
    entries = extract_legend(legend_pdf(REAL_STYLE)).entries
    assert entries["Z"].code == "Bezug", "Verbräuchen"
    assert entries["ZS"].kind == "meter", "Zähler"


def test_l20_a_summenmessung_meter_is_a_summenzaehler() -> None:
    assert extract_legend(legend_pdf(REAL_STYLE)).entries["ZS"].code == "Summenzähler"


def test_l24_zsv_is_the_svE_purpose() -> None:
    assert extract_legend(catalogue_pdf()).entries["Zsv"].code == "sVE"
    assert extract_legend(legend_pdf(REAL_STYLE)).entries["Zsv"].code == "sVE"


def test_l5_l9_a_table_after_the_next_heading_is_not_the_legend() -> None:
    """Berlin's legend ends at `Messtechnik`; a label-shaped cell under it is no entry."""
    top = 360.0 + ROW * len(LEGEND) + 90
    table = [
        Text(56.6, top, "ZW", 10.6),
        Text(85.0, top, "Wandlermessung der Messeinrichtungen", 10.6),
    ]
    entries = extract_legend(legend_pdf(LEGEND, table)).entries
    assert "ZW" not in entries
    assert "Z1" in entries
