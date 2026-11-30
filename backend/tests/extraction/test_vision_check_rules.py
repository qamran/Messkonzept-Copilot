"""MKC-25: the coordinator's ruling of 30.11.2026 on labels (decision 86): inner spaces do not
count ("Z 1" = "Z1"), the label text does."""

from typing import Any

from mkc.extraction.vision_check import compare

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
