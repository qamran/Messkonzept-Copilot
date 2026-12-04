"""MKC-52 (E7, feature 74): the runner on a seeded corpus, the judge metrics and the report.

Success criterion 2, shown on fixtures (no live call, coordinator ruling 1): precision@k and
recall@k per mode, and faithfulness, answer relevancy and context precision through
`ModelClient` roles. The corpus, the questions and the fakes are in `e7_fixtures.py`.

Pinned interface, `mkc.eval.e7` (the metric functions are in `test_e7_metrics.py`):

- `run_e7(session, questions, *, split, embedder, client=None, answer=None) -> E7Result`:
  the questions of `split` only. Each question's text goes to `mkc.rag.retriever.retrieve`
  unchanged (ruling 5: E7 does not depend on how `mkc.rag` builds its own queries), once
  per mode with `k = max(K_VALUES)`; retrieved and gold passages are compared by
  `(source_id, source_ref)`. A question without gold keys is not scored (None), never 0,
  and not counted in the means.
- The judged metrics run only with both `client` (a `ModelClient`) and `answer`, a callable
  `answer(question, contexts) -> str` given the hybrid mode's retrieved chunks
  (`RetrievedChunk`, best first). Every judge call is `client.chat_structured(role, ...)`
  with a role of `e7.JUDGE_ROLES` (new `e7_*` roles in `models.yaml` and `Role`), its system
  message the System section of its prompt file, the contexts only as
  `RetrievedChunk.as_prompt_data()`. The schemas' fields (the prompt contract):
  - faithfulness: `claims`, a list of `{claim: str, supported: bool}`; the score is the
    supported share; no claim gives None;
  - answer relevancy: `questions: list[str]` (questions the answer would answer) and
    `noncommittal: bool`; the score is the mean cosine between the question's and each
    generated question's `embed_query` vector, 0.0 when noncommittal, None without one;
  - context precision: one call per context, `useful: bool`; the score is
    `context_precision(verdicts)` in rank order.
  They are measured for every question of the split that retrieved a context, gold or not.
- `e7_report(result) -> dict` for `mkc.eval.report.write_report`: `suite` "e7", `split`,
  `k_values`, `modes`, `models` (the judge replies' model ids, sorted), `prompt_versions`
  (the three `e7_*` prompts when judged), `spend_eur`, `set_sizes` (`questions`, `scored`),
  `gold_unverified` (the split's slots with no user verdict), `notes`, flat `metrics`
  (`<mode>.precision@<k>`, `<mode>.recall@<k>`, `faithfulness`, `answer_relevancy`,
  `context_precision`; None when not measured) and one case per question (`key` = its id,
  `passed` = hybrid recall at the largest k is 1.0, None when not scored).
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import BaseMessage, SystemMessage
from sqlalchemy.orm import Session

from mkc.models.client import CallTrace, ModelClient
from tests.eval import e7_fixtures as fx
from tests.eval.e7_fixtures import DEV_QUESTIONS, INJECTION, MapEmbedder, judge_model, passages_in
from tests.models.test_client import Built, config

ROOT = Path(__file__).resolve().parents[3]

dim = fx.dim
e7_engine = fx.e7_engine
e7_session = fx.e7_session
questions_file = fx.questions_file
PROMPTS = {
    "claims": "e7_faithfulness.v1",
    "questions": "e7_answer_relevancy.v1",
    "useful": "e7_context_precision.v1",
}

RETRIEVAL = {
    "vector": {"precision@1": 0.5, "recall@1": 0.5, "precision@3": 0.5, "recall@3": 0.75,
               "precision@5": 0.4, "recall@5": 1.0},
    "keyword": {"precision@1": 1.0, "recall@1": 0.75, "precision@3": 0.5, "recall@3": 1.0,
                "precision@5": 0.3, "recall@5": 1.0},
    "hybrid": {"precision@1": 1.0, "recall@1": 0.75, "precision@3": 0.5, "recall@3": 1.0,
               "precision@5": 0.4, "recall@5": 1.0},
}  # fmt: skip
"""The dev split's means, by hand from `e7_fixtures` (d1 and d2 scored, d3 not)."""


def _questions(path: Path) -> Any:
    from mkc.eval.e7_set import load_questions

    return load_questions(path)


def _oracle(session: Session, question: str, dim: int) -> list[Any]:
    """The hybrid top 5, straight from the retriever."""
    from mkc.rag.retriever import retrieve

    return retrieve(question, 5, session=session, embedder=MapEmbedder(dim))


def _sections(version: str) -> dict[str, str]:
    content = (ROOT / "backend" / "prompts" / f"{version}.md").read_text(encoding="utf-8")
    found = re.findall(r"^## (\w+)\n(.*?)(?=^## |\Z)", content, re.M | re.S)
    return {name: body.strip() for name, body in found}


# --- retrieval ------------------------------------------------------------------------------


def test_retrieval_metrics_per_mode_on_the_seeded_corpus(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    from mkc.eval import e7

    result = e7.run_e7(
        e7_session, _questions(questions_file), split="dev", embedder=MapEmbedder(dim)
    )
    metrics = e7.e7_report(result)["metrics"]
    for mode, expected in RETRIEVAL.items():
        for name, value in expected.items():
            assert metrics[f"{mode}.{name}"] == pytest.approx(value), (mode, name)


def test_each_question_reaches_the_retriever_unchanged_and_only_its_split(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    from mkc.eval import e7

    embedder = MapEmbedder(dim)
    e7.run_e7(e7_session, _questions(questions_file), split="dev", embedder=embedder)
    assert set(embedder.queries) == set(DEV_QUESTIONS.values())


def test_the_report_names_sizes_cases_and_unverified_gold(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    from mkc.eval import e7

    result = e7.run_e7(
        e7_session, _questions(questions_file), split="dev", embedder=MapEmbedder(dim)
    )
    report = e7.e7_report(result)
    assert report["suite"] == "e7" and report["split"] == "dev"
    assert report["k_values"] == [1, 3, 5]
    assert report["modes"] == ["hybrid", "vector", "keyword"]
    assert report["set_sizes"] == {"questions": 3, "scored": 2}
    assert report["gold_unverified"] == 4
    assert any("MKC-365" in note for note in report["notes"]), "unverified gold is said"
    cases = {c["key"]: c for c in report["cases"]}
    assert set(cases) == set(DEV_QUESTIONS)
    assert cases["d1"]["passed"] is True and cases["d2"]["passed"] is True
    assert cases["d3"]["passed"] is None, "no gold: not scored, never a fail"


def test_the_test_split_runs_alone(e7_session: Session, questions_file: Path, dim: int) -> None:
    from mkc.eval import e7

    embedder = MapEmbedder(dim)
    result = e7.run_e7(e7_session, _questions(questions_file), split="test", embedder=embedder)
    report = e7.e7_report(result)
    assert embedder.queries and set(embedder.queries) == {"Was misst der Zähler im Netz?"}
    assert [c["key"] for c in report["cases"]] == ["t1"]
    assert report["metrics"]["vector.recall@1"] == 1.0


def test_without_a_judge_the_grounding_metrics_are_not_measured(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    from mkc.eval import e7

    result = e7.run_e7(
        e7_session, _questions(questions_file), split="dev", embedder=MapEmbedder(dim)
    )
    report = e7.e7_report(result)
    for name in ("faithfulness", "answer_relevancy", "context_precision"):
        assert name in report["metrics"] and report["metrics"][name] is None
    assert report["models"] == []
    assert not [v for v in report["prompt_versions"] if v.startswith("e7_")]
    assert any("not measured" in note for note in report["notes"])


def test_the_report_renders_through_write_report(
    e7_session: Session, questions_file: Path, dim: int, tmp_path: Path
) -> None:
    from mkc.eval import e7
    from mkc.eval.report import write_report

    result = e7.run_e7(
        e7_session, _questions(questions_file), split="dev", embedder=MapEmbedder(dim)
    )
    json_path, md_path = write_report(
        e7.e7_report(result), tmp_path, now=datetime(2026, 12, 3, 12, 0)
    )
    assert json_path.name == "03122026120000-e7.json"
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["metrics"]["hybrid.recall@5"] == 1.0
    markdown = md_path.read_text(encoding="utf-8")
    assert "hybrid.precision@5" in markdown and "keyword.recall@3" in markdown
    assert "| d1 |" in markdown and "| d3 |" in markdown


# --- the judge ------------------------------------------------------------------------------


def _respond(noncommittal: bool = False, claims: list[bool] | None = None) -> Any:
    supported = [True, True, False] if claims is None else claims

    def respond(fields: set[str], messages: list[BaseMessage]) -> dict[str, Any]:
        if "claims" in fields:
            return {"claims": [{"claim": f"c{i}", "supported": s} for i, s in enumerate(supported)]}
        if "questions" in fields:
            return {"questions": ["G1", "G2"], "noncommittal": noncommittal}
        if "useful" in fields:
            return {"useful": "Messstellenbetreiber" in passages_in(messages)}
        raise AssertionError(f"unexpected judge schema {sorted(fields)}")

    return respond


class Answerer:
    def __init__(self) -> None:
        self.calls: list[tuple[str, list[int]]] = []

    def __call__(self, question: str, contexts: list[Any]) -> str:
        self.calls.append((question, [c.chunk_id for c in contexts]))
        return f"Antwort zu: {question}"


def _judged(session: Session, questions_file: Path, dim: int, **respond: Any) -> Any:
    from mkc.eval import e7

    model = judge_model(_respond(**respond))
    traces: list[CallTrace] = []
    client = ModelClient(config(), Built(model), mode="live", tracers=[traces.append])  # type: ignore[arg-type]
    answer = Answerer()
    embedder = MapEmbedder(dim, {"G1": 1.0, "G2": 0.6})
    result = e7.run_e7(
        session, _questions(questions_file), split="dev", embedder=embedder, client=client,
        answer=answer,
    )  # fmt: skip
    return e7.e7_report(result), model, traces, answer


def _cp(verdicts: list[bool]) -> float:
    hits, total = 0, 0.0
    for rank, useful in enumerate(verdicts, start=1):
        if useful:
            hits += 1
            total += hits / rank
    return total / hits if hits else 0.0


def test_the_judged_metrics_on_fakes(e7_session: Session, questions_file: Path, dim: int) -> None:
    report, _model, _traces, _answer = _judged(e7_session, questions_file, dim)
    metrics = report["metrics"]
    assert metrics["faithfulness"] == pytest.approx(2 / 3)
    assert metrics["answer_relevancy"] == pytest.approx((1.0 + 0.6) / 2)
    expected = [
        _cp(["Messstellenbetreiber" in c.text for c in _oracle(e7_session, q, dim)])
        for q in DEV_QUESTIONS.values()
    ]
    assert metrics["context_precision"] == pytest.approx(sum(expected) / len(expected))


def test_the_answer_step_gets_the_hybrid_contexts(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    _report, _model, _traces, answer = _judged(e7_session, questions_file, dim)
    assert sorted(q for q, _ in answer.calls) == sorted(DEV_QUESTIONS.values())
    for question, ids in answer.calls:
        assert ids == [c.chunk_id for c in _oracle(e7_session, question, dim)], question


def test_a_noncommittal_answer_has_no_relevancy(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    report, *_ = _judged(e7_session, questions_file, dim, noncommittal=True)
    assert report["metrics"]["answer_relevancy"] == 0.0


def test_an_answer_without_claims_has_no_faithfulness(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    report, *_ = _judged(e7_session, questions_file, dim, claims=[])
    assert report["metrics"]["faithfulness"] is None


def test_every_judge_call_uses_an_e7_role_and_its_prompt(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    from mkc.eval import e7
    from mkc.models.types import ROLES

    _report, model, traces, _answer = _judged(e7_session, questions_file, dim)
    assert e7.JUDGE_ROLES and set(e7.JUDGE_ROLES) <= set(ROLES)
    assert all(r.startswith("e7_") for r in e7.JUDGE_ROLES), "new roles, not `judge`"
    assert traces and {t.role for t in traces} <= set(e7.JUDGE_ROLES)
    assert {t.method for t in traces} == {"chat_structured"}
    kinds = set()
    for messages, schema in zip(model.seen, model.schemas, strict=True):
        (kind,) = set(PROMPTS) & set(schema.model_fields)
        kinds.add(kind)
        system = [m for m in messages if isinstance(m, SystemMessage)]
        assert system and system[0].content == _sections(PROMPTS[kind])["System"], kind
    assert kinds == set(PROMPTS)


def test_one_context_precision_call_per_context(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    _report, model, _traces, _answer = _judged(e7_session, questions_file, dim)
    useful_calls = [s for s in model.schemas if "useful" in s.model_fields]
    contexts = sum(len(_oracle(e7_session, q, dim)) for q in DEV_QUESTIONS.values())
    assert len(useful_calls) == contexts


def test_passages_reach_the_judge_only_as_prompt_data(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    _report, model, _traces, _answer = _judged(e7_session, questions_file, dim)
    injected = next(c for c in _oracle(e7_session, DEV_QUESTIONS["d1"], dim) if c.text == INJECTION)
    joined = ["\n".join(str(m.content) for m in messages) for messages in model.seen]
    assert any(injected.as_prompt_data() in text for text in joined)
    for text in joined:
        assert INJECTION not in text, "a raw passage would close its wrapper"
        assert text.count("<retrieved_passage>") == text.count("</retrieved_passage>")


def test_the_judged_report_names_models_prompts_and_spend(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    report, *_ = _judged(e7_session, questions_file, dim)
    assert report["models"] == ["openrouter:a/cheap"]
    assert set(PROMPTS.values()) <= set(report["prompt_versions"])
    assert report["spend_eur"] is not None and float(report["spend_eur"]) > 0


# --- configuration and constraints ----------------------------------------------------------


def test_the_prompt_files_have_their_sections_and_treat_data_as_data() -> None:
    for version in PROMPTS.values():
        sections = _sections(version)
        assert {"System", "Instruction"} <= set(sections), version
        assert "data" in sections["System"] and "instruction" in sections["System"], version
        assert version.split(".")[0] in (ROOT / "backend" / "prompts" / f"{version}.md").read_text(
            encoding="utf-8"
        )


def test_the_judge_roles_are_configured_and_independent_of_the_answering_model() -> None:
    from mkc.eval import e7
    from mkc.gold.draft import model_family
    from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config

    models = load_models_config(DEFAULT_MODELS_FILE)
    explain = models.roles["explain"]
    for role in e7.JUDGE_ROLES:
        judge = models.roles[role]
        assert model_family(judge.provider, judge.model) != model_family(
            explain.provider, explain.model
        ), f"{role} must not judge its own family's answers"
        assert not judge.model.endswith("-contributor")


def test_no_ragas_and_no_provider_sdk() -> None:
    pyproject = (ROOT / "backend" / "pyproject.toml").read_text(encoding="utf-8").lower()
    assert "ragas" not in pyproject
    files = sorted((ROOT / "backend" / "src" / "mkc" / "eval").glob("e7*.py"))
    assert {f.name for f in files} >= {"e7.py", "e7_set.py"}
    sdk = re.compile(
        r"^\s*(from|import)\s+(ragas|openai|anthropic|google\.genai|google\.generativeai|"
        r"langchain_openai|langchain_anthropic|langchain_google\w*|httpx\w*)\b",
        re.M,
    )
    for path in files:
        assert not sdk.search(path.read_text(encoding="utf-8")), path.name


# --- guards on the fixtures (green before the build) ----------------------------------------


def test_the_fixture_corpus_ranks_as_its_docstring_says(e7_session: Session, dim: int) -> None:
    """The hand-made means above rest on these hybrid orders (chunks numbered 1 to 6)."""
    from tests.eval.e7_fixtures import CORPUS

    number = {text: i for i, (_, _, text, _) in enumerate(CORPUS, start=1)}

    def order(question: str) -> list[int]:
        return [number[c.text] for c in _oracle(e7_session, question, dim)]

    assert order(DEV_QUESTIONS["d1"]) == [2, 4, 1, 3, 5]
    assert order(DEV_QUESTIONS["d2"]) == [1, 2, 3, 4, 5]
    assert order(DEV_QUESTIONS["d3"]) == [1, 2, 3, 4, 5]


def test_the_judge_fake_answers_a_structured_call() -> None:
    from pydantic import BaseModel

    class Useful(BaseModel):
        useful: bool

    model = judge_model(lambda fields, _messages: {"useful": fields == {"useful"}})
    client = ModelClient(config(), Built(model), mode="live")  # type: ignore[arg-type]
    from mkc.models.types import Message

    reply = client.chat_structured("explain", [Message(role="user", content="x")], Useful)
    assert reply.parsed == {"useful": True}
    assert reply.model_id == "openrouter:a/cheap" and reply.usage.cost_eur > 0
