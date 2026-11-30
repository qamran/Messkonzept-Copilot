"""MKC-47: the typed calls of `DecisionClient` (the ticket's interface) and Score questions.

`noul(q, state) -> float`, `choice(q, criteria, state) -> ChoiceAnswer` and
`score(q, rubric, state) -> ScoreAnswer`, each one request with one question, on top of
MKC-46's `decide`. Offline, with a scripted decision model. The pins are in
`handoff/lane-c.md`, "Red tests (MKC-47)".
"""

import importlib
from types import ModuleType
from typing import Any

import pytest
from langchain_core.decisions import Choice, Noul, Score

from tests.decision.fakes import ScriptedDecisionModel, choice, noul, score

STATE = "Synthetic household site: one PV system (9.8 kWp), one heat pump, one meter."
SEGMENTS = {
    "household": "A private household.",
    "commercial": "A business on low voltage.",
}
RUBRIC = ["Nothing to check.", "Some fields to check.", "Many fields to check."]


def _client() -> ModuleType:
    return importlib.import_module("mkc.decision.client")


def _types() -> ModuleType:
    return importlib.import_module("mkc.decision.types")


def _scripted(body: dict[str, Any]) -> ScriptedDecisionModel:
    return ScriptedDecisionModel(answer=lambda _state, _qid, _q: body)


def test_noul_returns_the_probability_of_yes() -> None:
    model = _scripted(noul(0.83))
    p = _client().DecisionClient(model).noul("Does the site have a PV system?", STATE)
    assert p == pytest.approx(0.83)
    ((state, questions),) = model.seen
    assert state == STATE
    (question,) = questions.values()
    assert isinstance(question, Noul)
    assert question.instructions == "Does the site have a PV system?"


def test_choice_returns_our_choice_answer() -> None:
    t = _types()
    model = _scripted(choice("household", {"household": 0.9, "commercial": 0.1}, 0.8))
    answer = _client().DecisionClient(model).choice("Which segment?", SEGMENTS, STATE)
    assert isinstance(answer, t.ChoiceAnswer)
    assert answer.choice == "household"
    assert answer.probabilities == {"household": 0.9, "commercial": 0.1}
    assert answer.confidence == pytest.approx(0.8)
    ((_, questions),) = model.seen
    (question,) = questions.values()
    assert isinstance(question, Choice)
    assert question.criteria == SEGMENTS


def test_choice_outside_the_criteria_is_a_decision_error() -> None:
    t = _types()
    model = _scripted(choice("medium_voltage", {"medium_voltage": 1.0}, 1.0))
    with pytest.raises(t.DecisionError):
        _client().DecisionClient(model).choice("Which segment?", SEGMENTS, STATE)


def test_score_returns_our_score_answer() -> None:
    t = _types()
    model = _scripted(score(1.6, {0: 0.1, 1: 0.2, 2: 0.7}, 0.6))
    answer = _client().DecisionClient(model).score("How much to check?", RUBRIC, STATE)
    assert isinstance(answer, t.ScoreAnswer)
    assert answer.score == pytest.approx(1.6)
    assert answer.probabilities == {0: 0.1, 1: 0.2, 2: 0.7}
    assert answer.confidence == pytest.approx(0.6)
    ((_, questions),) = model.seen
    (question,) = questions.values()
    assert isinstance(question, Score)
    assert question.criteria == RUBRIC


def test_a_score_rubric_needs_two_levels() -> None:
    t = _types()
    with pytest.raises(ValueError):
        t.ScoreQuestion(instructions="How much?", criteria=["only one"])


def test_decide_takes_score_questions_next_to_nouls_and_choices() -> None:
    t = _types()

    def answer(_state: Any, qid: str, _q: Any) -> dict[str, Any]:
        return score(0.4, {0: 0.6, 1: 0.4}, 0.5) if qid == "effort" else noul(0.9)

    model = ScriptedDecisionModel(answer=answer)
    decisions = (
        _client()
        .DecisionClient(model)
        .decide(
            STATE,
            {
                "has_pv": t.NoulQuestion(instructions="PV?"),
                "effort": t.ScoreQuestion(instructions="Effort?", criteria=["low", "high"]),
            },
        )
    )
    assert decisions.scores["effort"].score == pytest.approx(0.4)
    assert decisions.nouls["has_pv"].probability == pytest.approx(0.9)
    assert decisions.choices == {}


def test_a_noul_answer_to_a_score_question_is_a_decision_error() -> None:
    t = _types()
    model = _scripted(noul(0.5))
    with pytest.raises(t.DecisionError):
        _client().DecisionClient(model).score("How much to check?", RUBRIC, STATE)
