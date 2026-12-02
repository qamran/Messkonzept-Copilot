"""MKC-317: the advisor routes carry the separating facts (no database: `/questions` only).

`POST /api/advisor/questions` takes the new PV facts in its `SiteFacts` body and asks the
nested questions (`test_separating_facts.py`); `POST /api/advisor/facts` returns them as the
model extracted them.
"""

from typing import Any

from tests.advisor.fakes import household
from tests.advisor.test_api import Setup

QUESTIONS = "/api/advisor/questions"


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _yes_case(**pv: Any) -> dict[str, Any]:
    return {
        "operator_id": "x",
        "pv": {"kwp": None, "feed_in": "surplus", "generation_metered": True} | pv,
        "battery": {"present": True, "inverter": "separate"},
        "sve": [],
        "extra_households": 0,
        "unknown": ["pv.kwp"],
        "out_of_scope": [],
    }


def test_the_questions_route_asks_for_several_plants(setup: Setup, token: str) -> None:
    api, model = setup(household())

    response = api.post(QUESTIONS, json=_yes_case(), headers=_auth(token))

    assert response.status_code == 200
    assert [(q["field"], q["options"]) for q in response.json()] == [
        ("pv.several_plants", ["yes", "no"])
    ]
    assert model.seen == []


def test_the_questions_route_asks_for_the_delimitation(setup: Setup, token: str) -> None:
    api, _model = setup(household())

    response = api.post(QUESTIONS, json=_yes_case(several_plants=True), headers=_auth(token))

    assert response.status_code == 200
    assert [q["field"] for q in response.json()] == ["pv.delimitation"]


def test_the_questions_route_asks_nothing_once_answered(setup: Setup, token: str) -> None:
    api, _model = setup(household())
    body = _yes_case(several_plants=True, delimitation=False)

    response = api.post(QUESTIONS, json=body, headers=_auth(token))

    assert response.status_code == 200
    assert response.json() == []


def test_the_facts_route_returns_the_new_facts(setup: Setup, token: str) -> None:
    parsed = household()
    parsed["pv"] = parsed["pv"] | {"generation_metered": True, "several_plants": True}
    api, _model = setup(parsed)

    response = api.post(
        "/api/advisor/facts", json={"text": "EFH mit zwei PV-Anlagen", "operator_id": "x"},
        headers=_auth(token),
    )  # fmt: skip

    assert response.status_code == 200
    pv = response.json()["pv"]
    assert (pv["several_plants"], pv["delimitation"]) == (True, None)
