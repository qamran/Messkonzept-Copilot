"""MKC-26.2 (development agent): the gate on `count_mismatch` (decision 91).

A marker is only counted when its footnote names a kind the model read with it and the page
text shows it: on real Berlin pages `*2)` is sometimes about the battery or something else
(pp. 18, 22), and a marker drawn as a graphic is not in the text (p. 8). Counting those would
make a read invalid that no re-render can fix. `check` is a pure function of the read, the
legend and the page's text lines and footnotes.
"""

from mkc.extraction.diagram import ReadTopology, check
from mkc.extraction.legend import Legend


def read(*components: dict[str, object]) -> ReadTopology:
    meters = [{"label": "Z1", "purpose": "Zweirichtung", "directions": ["Bezug"]}]
    return ReadTopology.model_validate({"meters": meters, "components": list(components)})


WR3 = {"kind": "WR", "label": None, "marker": "*3", "attached_to": "Z1"}


def codes(findings: list[dict[str, object]]) -> list[object]:
    return [f["code"] for f in findings]


def test_a_marker_whose_footnote_names_another_thing_is_not_counted() -> None:
    lines = ["Z 1", "*3", "*3", "*3) Messung nach Vorgabe des Netzbetreibers"]
    found = check(read(WR3), Legend(), lines, [lines[-1]])
    assert "count_mismatch" not in codes(found)
    assert "symbol_unmatched" in codes(found), "flagged for review instead"


def test_a_marker_the_page_text_does_not_show_is_not_counted() -> None:
    footnote = "*3) Bei KWK-Anlagen kann auf Wechselrichter verzichtet werden"
    found = check(read(WR3, WR3), Legend(), ["Z 1", footnote], [footnote])
    assert "count_mismatch" not in codes(found)
    assert "symbol_unmatched" not in codes(found)


def test_a_spaced_marker_is_counted_and_a_footnote_line_is_not() -> None:
    footnote = "* 3) Bei KWK-Anlagen kann auf Wechselrichter verzichtet werden"
    lines = ["Z 1", "* 3", "*3", footnote]
    assert "count_mismatch" in codes(check(read(WR3), Legend(), lines, [footnote]))
    assert "count_mismatch" not in codes(check(read(WR3, WR3), Legend(), lines, [footnote]))
