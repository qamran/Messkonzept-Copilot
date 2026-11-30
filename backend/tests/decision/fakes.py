"""A fake decision model for the decision-layer tests (no network, no key).

It is a `langchain_core.decisions.BaseDecisionModel`, the same base class as
`langchain_typesafe.TypeSafeClassifier`, so `DecisionClient` sees what it sees in production:
it replays one canned `ClassifierResponse` and records each request.
"""

from collections.abc import Callable
from typing import Any

from langchain_core.decisions import BaseDecisionModel, ClassifierResponse
from pydantic import Field


class FakeDecisionModel(BaseDecisionModel):
    model: str = "~typesafe/jev-latest"
    body: dict[str, Any] = Field(default_factory=dict)
    seen: list[tuple[Any, dict[str, Any]]] = Field(default_factory=list)

    @property
    def _provider(self) -> str:
        return "fake"

    def _classify(self, state: Any, questions: dict[str, Any]) -> ClassifierResponse:
        self.seen.append((state, dict(questions)))
        return ClassifierResponse.model_validate(self.body)


Answerer = Callable[[Any, str, Any], dict[str, Any]]
"""(state, question id, LangChain question) -> one answer body (`noul`, `choice`, `score`)."""


class ScriptedDecisionModel(BaseDecisionModel):
    """MKC-47: answers every question it is asked through `answer`, so a test pins what the
    answer depends on (the state, the question id or the question's type) and nothing else.
    `seen` records each request: (state, {question id: LangChain question})."""

    model: str = "jev-scripted"
    answer: Any
    seen: list[tuple[Any, dict[str, Any]]] = Field(default_factory=list)

    @property
    def _provider(self) -> str:
        return "fake"

    def _classify(self, state: Any, questions: dict[str, Any]) -> ClassifierResponse:
        self.seen.append((state, dict(questions)))
        answers = {qid: self.answer(state, qid, q) for qid, q in questions.items()}
        return ClassifierResponse.model_validate(response(answers, model=self.model))


def score(value: float, probabilities: dict[int, float], confidence: float) -> dict[str, Any]:
    return {
        "type": "score",
        "score": value,
        "legend": {level: f"level {level}" for level in probabilities},
        "probabilities": probabilities,
        "confidence": confidence,
    }


def noul(probability: float) -> dict[str, Any]:
    return {"type": "noul", "noul": probability}


def choice(label: str, probabilities: dict[str, float], confidence: float) -> dict[str, Any]:
    return {
        "type": "choice",
        "choice": label,
        "probabilities": probabilities,
        "confidence": confidence,
    }


def response(answers: dict[str, dict[str, Any]], model: str = "jev-1.13.0") -> dict[str, Any]:
    return {"model": model, "answers": answers, "usage": {"input_tokens": 9, "output_tokens": 3}}
