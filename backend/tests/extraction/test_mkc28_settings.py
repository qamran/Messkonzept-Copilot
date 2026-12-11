"""MKC-28: the model role, the runbook and a carried MKC-26 finding (coordinator rulings 3, 5, 6).

- Ruling 3: the role `infer_lbs` is a `Role` and the packaged `models.yaml` routes it to
  OpenRouter `google/gemini-3.8-flash` (already priced).
- Ruling 5: Berlin prints generators as `G1`, `G2` (concept 5, p. 21); `read_diagram`'s
  legend match accepts a numeric suffix there, as it accepts `Z2a`. A meter `Z9` stays
  `label_not_in_legend` (`test_read_diagram.py`), so the suffix rule must not make every
  `Z<n>` the legend's `Z` (assumption 9).
- Ruling 6: the runbook names `MKC_RENDER_MAX_PIXELS` and `MKC_PROMPTS_DIR`.
"""

from pathlib import Path

from mkc.extraction.diagram import ReadTopology, check
from mkc.extraction.legend import extract_legend
from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config
from mkc.models.types import ROLES
from tests.extraction.validation import document

REPO = Path(__file__).resolve().parents[3]
RUNBOOK = REPO / "docs" / "251120261645-runbook.md"


def test_infer_lbs_is_a_role() -> None:
    assert "infer_lbs" in ROLES


def test_the_packaged_models_file_routes_infer_lbs() -> None:
    config = load_models_config(DEFAULT_MODELS_FILE)
    role = config.roles["infer_lbs"]
    assert (role.provider, role.model) == (
        "openrouter",
        "x-ai/grok-4.5",
    )  # MKC-365: the E6 bake-off choice (decision 339)


def _labels_flagged(meters: list[dict[str, object]], components: list[dict[str, object]]) -> str:
    read = ReadTopology.model_validate({"meters": meters, "components": components})
    findings = check(read, extract_legend(document()), [], [])
    return " ".join(str(f) for f in findings if f["code"] == "label_not_in_legend")


Z1 = {"label": "Z1", "purpose": "Zweirichtung", "directions": ["Bezug", "Einspeisung"]}
Z2A = {"label": "Z2a", "purpose": "Erzeugung", "directions": ["Einspeisung"], "upstream": "Z1"}
Z2B = {"label": "Z2b", "purpose": "Erzeugung", "directions": ["Einspeisung"], "upstream": "Z1"}


def test_numbered_generators_count_as_the_legends_g() -> None:
    components = [
        {"kind": "G", "label": "G1", "attached_to": "Z2a"},
        {"kind": "G", "label": "G2", "attached_to": "Z2b"},
    ]
    flagged = _labels_flagged([Z1, Z2A, Z2B], components)
    assert "G1" not in flagged and "G2" not in flagged, flagged


def test_an_alphabetic_suffix_still_counts() -> None:
    """Guard (green): `Z2a`, `Z2b` count as `Z2` (MKC-26)."""
    assert _labels_flagged([Z1, Z2A, Z2B], []) == ""


def test_the_runbook_names_the_extraction_settings() -> None:
    text = RUNBOOK.read_text(encoding="utf-8")
    for name in ("MKC_RENDER_MAX_DPI", "MKC_RENDER_MAX_PIXELS", "MKC_PROMPTS_DIR"):
        assert name in text, name
