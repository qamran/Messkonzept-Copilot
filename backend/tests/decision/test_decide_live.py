"""MKC-47: the typed calls live, on both backends, with synthetic text only.

Spends real money (each backend: four short calls) and needs `MKC_OPENROUTER_API_KEY`, so
it is deselected by default. Run it on purpose, with the coordinator's go (lane C budget:
EUR 0.50 in total for MKC-47), and log every call with its printed cost in
`handoff/lane-c.md`:

    cd backend && uv run --env-file .env pytest -m live tests/decision/test_decide_live.py -v
"""

import pytest

from mkc.config import Settings

pytestmark = pytest.mark.live

STATE = (
    "Synthetic household site in Musterstadt: a single-family house with one PV system "
    "(9.8 kWp) and one heat pump, no wallbox, connected to the low-voltage grid."
)
SEGMENTS = {
    "household": "A private household on low voltage.",
    "commercial": "A business on low voltage.",
    "medium_voltage": "A site connected to medium voltage.",
    "off_topic": "Not a metering site at all.",
}
RUBRIC = ["Simple: one meter.", "Some components to check.", "Many components to check."]


@pytest.mark.parametrize("backend", ["llm", "jev"])
def test_typed_calls_round_trip(backend: str) -> None:
    settings = Settings(decision_backend=backend)
    if not settings.openrouter_api_key.get_secret_value():
        pytest.skip("no API key for openrouter")
    from mkc.decision.client import DecisionClient

    client = DecisionClient.from_settings(settings)
    assert client.noul("Does the site have a PV system?", STATE) > 0.5
    assert client.noul("Does the site have a wallbox?", STATE) < 0.5
    segment = client.choice("Which segment is this site?", SEGMENTS, STATE)
    assert segment.choice == "household"
    effort = client.score("How much is there to check?", RUBRIC, STATE)
    assert 0.0 <= effort.score <= len(RUBRIC) - 1
