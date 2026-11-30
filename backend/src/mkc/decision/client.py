"""`DecisionClient` (MKC-46, MKC-47): one request per call, typed answers back.

It takes any `langchain_core.decisions.BaseDecisionModel` (Jev on OpenRouter from
`mkc.models.providers.build_decision_model`, or a fake in tests) and imports no provider
package. Every question about one state goes in one request; the reply is checked against
the questions and converted into `mkc.decision.types`.

`decide` asks up to 32 questions at once; `noul`, `choice` and `score` (MKC-47) ask one.
"""

from collections.abc import Mapping, Sequence

from langchain_core.decisions import (
    BaseDecisionModel,
    Choice,
    ClassifierResponse,
    Noul,
    NoulCriteria,
    Score,
)
from langchain_core.decisions import ChoiceAnswer as LcChoiceAnswer
from langchain_core.decisions import NoulAnswer as LcNoulAnswer
from langchain_core.decisions import Question as LcQuestion
from langchain_core.decisions import ScoreAnswer as LcScoreAnswer

from mkc.config import Settings
from mkc.decision.types import (
    ChoiceAnswer,
    ChoiceQuestion,
    DecisionError,
    Decisions,
    NoulAnswer,
    NoulQuestion,
    Question,
    ScoreAnswer,
    ScoreQuestion,
)
from mkc.models.client import Classifier, ModelClient

MAX_QUESTIONS = 32
"""The most questions one request may carry (the decision API's limit)."""

_ONE = "q"
"""The question id of a typed call's single question."""


class DecisionClient:
    """With `classify` (set by `from_settings` for `jev`), a provider error leaves as
    `TransientModelError`, `ModelAuthError` or `DecisionError`, the original as `__cause__`."""

    def __init__(
        self, decision_model: BaseDecisionModel, *, classify: Classifier | None = None
    ) -> None:
        self._model = decision_model
        self._classify = classify

    @classmethod
    def from_settings(
        cls, settings: Settings, *, model_client: ModelClient | None = None
    ) -> "DecisionClient":
        """The backend `MKC_DECISION_BACKEND` names: `llm` (the default, decision 69) answers
        through `model_client` (or one built from `settings`) on the role `decide`; `jev`
        through `build_decision_model` (looked up when called). Both map provider errors with
        `classify_decision_error`, so every failed call leaves as a `ModelError`."""
        from mkc.models import providers  # provider packages stay in the factory

        if settings.decision_backend == "jev":
            model = providers.build_decision_model(settings)
            return cls(model, classify=providers.classify_decision_error)
        from mkc.decision.llm import LlmDecisionModel

        client = model_client if model_client is not None else ModelClient.from_settings(settings)
        return cls(LlmDecisionModel(client=client), classify=providers.classify_decision_error)

    def decide(self, state: str, questions: Mapping[str, Question]) -> Decisions:
        """Ask every question about `state` in one request."""
        if not questions:
            raise ValueError("a decision request needs at least one question")
        if len(questions) > MAX_QUESTIONS:
            raise ValueError(
                f"a decision request takes at most {MAX_QUESTIONS} questions, got {len(questions)}"
            )
        sent = {qid: _to_langchain(question) for qid, question in questions.items()}
        try:
            response = self._model.invoke({"state": state, "questions": sent})
        except Exception as error:
            mapped = self._classify(error) if self._classify is not None else None
            if mapped is not None:
                raise mapped from error
            raise
        return _parse(response, questions)

    def noul(self, question: str, state: str) -> float:
        """The probability that the answer to the yes/no `question` about `state` is yes."""
        asked = NoulQuestion(instructions=question)
        return self.decide(state, {_ONE: asked}).nouls[_ONE].probability

    def choice(self, question: str, criteria: Mapping[str, str], state: str) -> ChoiceAnswer:
        """One label of `criteria` (label -> what it means) for `state`."""
        asked = ChoiceQuestion(instructions=question, criteria=dict(criteria))
        return self.decide(state, {_ONE: asked}).choices[_ONE]

    def score(self, question: str, rubric: Sequence[str], state: str) -> ScoreAnswer:
        """The level of `state` on `rubric` (the levels in order, level 0 first)."""
        asked = ScoreQuestion(instructions=question, criteria=list(rubric))
        return self.decide(state, {_ONE: asked}).scores[_ONE]


def _to_langchain(question: Question) -> LcQuestion:
    if isinstance(question, ChoiceQuestion):
        return Choice(instructions=question.instructions, criteria=dict(question.criteria))
    if isinstance(question, ScoreQuestion):
        return Score(instructions=question.instructions, criteria=list(question.criteria))
    criteria = (
        NoulCriteria(true=question.yes, false=question.no) if question.yes or question.no else None
    )
    return Noul(instructions=question.instructions, criteria=criteria)


def _parse(response: ClassifierResponse, questions: Mapping[str, Question]) -> Decisions:
    nouls: dict[str, NoulAnswer] = {}
    choices: dict[str, ChoiceAnswer] = {}
    scores: dict[str, ScoreAnswer] = {}
    for qid, question in questions.items():
        answer = response.answers.get(qid)
        if answer is None:
            raise DecisionError(f"the decision model gave no answer to question {qid!r}")
        if isinstance(question, ChoiceQuestion):
            if not isinstance(answer, LcChoiceAnswer):
                raise DecisionError(
                    f"question {qid!r} asked for a choice, the answer is {answer.type!r}"
                )
            if answer.choice not in question.criteria:
                raise DecisionError(
                    f"question {qid!r}: the label {answer.choice!r} is not in the criteria"
                )
            choices[qid] = ChoiceAnswer(
                choice=answer.choice,
                probabilities=dict(answer.probabilities),
                confidence=answer.confidence,
            )
        elif isinstance(question, ScoreQuestion):
            if not isinstance(answer, LcScoreAnswer):
                raise DecisionError(
                    f"question {qid!r} asked for a score, the answer is {answer.type!r}"
                )
            scores[qid] = ScoreAnswer(
                score=answer.score,
                probabilities=dict(answer.probabilities),
                confidence=answer.confidence,
            )
        else:
            if not isinstance(answer, LcNoulAnswer):
                raise DecisionError(
                    f"question {qid!r} asked for a noul, the answer is {answer.type!r}"
                )
            nouls[qid] = NoulAnswer(probability=answer.noul)
    return Decisions(nouls=nouls, choices=choices, scores=scores, model_id=response.model)
