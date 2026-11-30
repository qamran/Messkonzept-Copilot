"""MKC-26.1 (development agent): the SachsenNetze legend, and both real legends (live).

SachsenNetze ("Standard-Messkonzepte in Niederspannung", 09/2025, page 9) draws its legend:
the heading `Legende Komponenten`, each label printed inside its symbol (11 pt, a subscript
beside some), the wording in 16 pt to the right of the symbol, or in 11 pt right beside the
label (SE), or under it (sVE). The positions below were read from the real page on
30.11.2026 (pdfplumber words); only labels and wordings are copied (the facts), no prose.
The coordinator's ruling: read it by code, no model call; an empty legend if that fails.
"""

import pytest

from mkc.extraction.operators import load_operators
from tests.extraction.conftest import Text
from tests.extraction.sachsen_pdf import make_landscape_pdf

SACHSEN_LEGEND_PAGE = [
    Text(27.5, 29.9, "Standard Messkonzepte", 21),
    Text(27.5, 55.1, "Legende Komponenten", 21),
    Text(92.5, 109.5, "Z", 11),
    Text(99.3, 115.0, "1;2;3;n", 7.3),
    Text(183.5, 107.8, "zu definierende Messstelle", 16),
    Text(101.8, 170.7, "Z", 11),
    Text(108.5, 176.3, "n", 7.3),
    Text(183.5, 166.1, "optionale Messstelle", 16),
    Text(115.0, 231.7, "S", 11),
    Text(122.3, 237.3, "1", 7.3),
    Text(183.5, 229.7, "Energieflusssensor", 16),
    Text(64.1, 266.7, "Pfeilrichtung = zu verhindernde", 8),
    Text(64.1, 276.3, "Energieflussrichtung", 8),
    Text(129.8, 318.7, "SE", 11),
    Text(155.2, 318.4, "Steuereinrichtung", 11.1),
    Text(308.3, 319.7, "GW", 6),
    Text(372.3, 316.7, "Smart Meter Gateway", 16),
    Text(128.8, 354.3, "sVE", 11),
    Text(114.0, 375.1, "steuerbare", 11),
    Text(85.2, 388.3, "Verbrauchseinrichtung", 11),
    Text(304.1, 385.3, "EMS", 11),
    Text(372.1, 373.1, "Energie Management", 16),
    Text(372.1, 392.3, "System", 16),
    Text(63.0, 429.2, "SLP / SEP = Standardlastprofil / Standardeinspeiseprofil", 16),
    Text(63.0, 458.0, "RLM /REM = Registrierende Leistungsmessung", 16),
    Text(27.5, 510.1, "9 | Standard-Messkonzepte in Niederspannung 09/2025 | extern", 7.6),
]

SACHSEN_WORDINGS = {
    "Z": "zu definierende Messstelle",
    "S": "Energieflusssensor",
    "SE": "Steuereinrichtung",
    "GW": "Smart Meter Gateway",
    "sVE": "steuerbare Verbrauchseinrichtung",
    "EMS": "Energie Management System",
}


def sachsen_legend():  # type: ignore[no-untyped-def]
    from mkc.extraction.legend import extract_legend

    cover = [Text(72, 229, "Standard-Messkonzepte in Niederspannung", 20)]
    return extract_legend(make_landscape_pdf([cover, SACHSEN_LEGEND_PAGE]))


def test_the_sachsen_legend_is_read_with_its_wordings() -> None:
    legend = sachsen_legend()
    assert legend.page == 2
    assert {label: e.wording for label, e in legend.entries.items()} == SACHSEN_WORDINGS


def test_a_messstelle_is_a_meter_and_the_rest_are_devices() -> None:
    entries = sachsen_legend().entries
    assert entries["Z"].kind == "meter"
    assert entries["Z"].code is None, "a meter 'to be defined' has no purpose of ours"
    assert {label for label, e in entries.items() if e.kind == "device"} == set(
        SACHSEN_WORDINGS
    ) - {"Z"}


def test_sachsen_device_codes_are_ours_or_none() -> None:
    entries = sachsen_legend().entries
    codes = {label: e.code for label, e in entries.items() if e.kind == "device"}
    assert codes == {"S": "S", "SE": "SE", "sVE": "sVE", "GW": None, "EMS": None}


# --- live: both public catalogues, no model call --------------------------------------------


def fetch(operator_id: str) -> bytes:
    from mkc.extraction.fetch import http_get

    operator = load_operators()[operator_id]
    return http_get(operator.url, allowed_hosts=operator.allowed_hosts).content


@pytest.mark.live
def test_the_real_berlin_legend() -> None:
    from mkc.extraction.legend import extract_legend

    legend = extract_legend(fetch("stromnetz-berlin"))
    assert legend.page == 3
    assert set(legend.entries) == {"Z1", "Z2", "Z3", "vZ", "Zsv", "Z", "S", "SE", "SV", "G", "B"}
    codes = {label: e.code for label, e in legend.entries.items()}
    assert codes["Z1"] == "Zweirichtung" and codes["Z2"] == "Erzeugung"
    assert codes["Z3"] == "Abgrenzung" and codes["Zsv"] == "sVE"
    assert {label for label, e in legend.entries.items() if e.kind == "device"} == {
        "S", "SE", "SV", "G", "B"
    }  # fmt: skip


@pytest.mark.live
def test_the_real_sachsen_legend() -> None:
    from mkc.extraction.legend import extract_legend

    legend = extract_legend(fetch("sachsennetze"))
    assert legend.page == 9
    assert {label: e.wording for label, e in legend.entries.items()} == SACHSEN_WORDINGS
