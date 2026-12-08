"""MKC-595.14 (issue #609), success criterion 2 at every call site: a stored edit of a prompt's
editable part reaches the messages that call site sends, its fixed parts too, and the call's
trace names the stored version. The red tests prove it for `e3_judge` and the harness; these
cover the other call sites. A fake store stands in for the table (no database), a fake chat
model records the messages (no live call).
"""

import contextlib
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, cast

import pytest

from mkc.models.client import CallTrace, ModelClient
from mkc.models.prompt_catalog import default_prompt
from mkc.models.settings import SettingsStore, StoredVersion
from tests.models.fakes import FakeChatModel, ai, fake
from tests.models.test_client import Built, config

ROW = 7


def marker(prompt_id: str) -> str:
    return f"EDITED-{prompt_id}-TASK"


class EveryPromptEdited:
    """A `SettingsStore` stand-in: every prompt has a stored edit, no role has one."""

    def latest(self, kind: str, key: str) -> StoredVersion | None:
        if kind != "prompt":
            return None
        value = {"part": None, "text": marker(key)}
        return StoredVersion(ROW, "prompt", key, value, False, "test", "u", datetime.now(UTC))

    def latest_all(self, kind: str) -> dict[str, StoredVersion]:
        return {}


def build(model: FakeChatModel, cfg: Any = None) -> tuple[ModelClient, list[CallTrace]]:
    traces: list[CallTrace] = []
    store = cast(SettingsStore, EveryPromptEdited())
    client = ModelClient(cfg or config(), Built(model), tracers=[traces.append], overrides=store)
    return client, traces


def _text(content: Any) -> str:
    """A message's text; a message with images holds a list of blocks."""
    if isinstance(content, list):
        return "\n".join(b["text"] for b in content if isinstance(b, dict) and "text" in b)
    return str(content)


def sent(model: FakeChatModel, call: int = 0) -> str:
    return "\n".join(_text(m.content) for m in model.seen[call])


def tolerant(run: Callable[[], Any]) -> None:
    """The fake's reply need not parse: only what was sent is checked."""
    with contextlib.suppress(Exception):  # a reply the site rejects is fine here
        run()


def fixed_texts(prompt_id: str) -> list[str]:
    return [p.text for p in default_prompt(prompt_id).parts if not p.editable]


def check(prompt_id: str, model: FakeChatModel, traces: list[CallTrace], call: int = 0) -> None:
    text = sent(model, call)
    assert marker(prompt_id) in text
    for fixed in fixed_texts(prompt_id):
        assert fixed.strip() in text, (prompt_id, fixed[:40])
    assert f"{prompt_id}.db{ROW}" in [t.prompt_version for t in traces]


def test_facts() -> None:
    from mkc.advisor.facts import extract_facts

    model = fake(ai("not a reply"))
    client, traces = build(model)
    tolerant(lambda: extract_facts("Ein Haus mit PV.", "stromnetz-berlin", client))
    check("facts", model, traces)


def test_decide() -> None:
    from mkc.advisor.facts import FACT_TEXT
    from mkc.decision.client import DecisionClient
    from mkc.decision.llm import LlmDecisionModel
    from mkc.decision.wiring import advisor_questions

    model = fake(ai("not a reply"))
    client, traces = build(model)
    decisions = DecisionClient(LlmDecisionModel(client=client))
    tolerant(lambda: decisions.decide("Ein Haus.", advisor_questions(FACT_TEXT.items())))
    check("decide", model, traces)


def test_rule_draft_and_rule_check() -> None:
    from mkc.advisor.drafting import ConditionCheck, DraftedCondition, draft_with_cost
    from tests.advisor.scenarios import C4
    from tests.advisor.test_drafting import AGREE, PAGE, PAGE_TEXT, drafted, models

    model = fake(
        ai("", tool_calls=[{"id": "d", "name": DraftedCondition.__name__, "args": drafted()}]),
        ai("", tool_calls=[{"id": "c", "name": ConditionCheck.__name__, "args": AGREE}]),
    )
    client, traces = build(model, models())
    draft_with_cost(C4, {PAGE: PAGE_TEXT}, client)
    check("rule_draft", model, traces, 0)
    check("rule_check", model, traces, 1)


def test_rerank() -> None:
    from mkc.rag.rerank import rerank_strict
    from tests.rag.test_rerank_mutation_gaps import CHUNKS, QUERY

    model = fake(ai("not a reply"))
    client, traces = build(model)
    tolerant(lambda: rerank_strict(QUERY, CHUNKS, client=client))
    check("rerank", model, traces)


@pytest.mark.parametrize(
    ("prompt_id", "metric"),
    [
        ("e7_faithfulness", "faithfulness"),
        ("e7_answer_relevancy", "answer_relevancy"),
    ],
)
def test_the_e7_judge(prompt_id: str, metric: str) -> None:
    from types import SimpleNamespace

    from mkc.eval.e7 import _Judge

    model = fake(ai("not a reply"))
    client, traces = build(model)
    judge = _Judge(client=client, embedder=cast(Any, None))
    answer = SimpleNamespace(text="Der MSB misst.", contexts=[], record=None)
    tolerant(lambda: getattr(judge, metric)("Wer misst?", answer))
    check(prompt_id, model, traces)


def test_gold_draft() -> None:
    from mkc.gold.draft import draft_concept
    from tests.gold.conftest import GOLD_LEGEND
    from tests.gold.test_gold_draft import custom_config

    model = fake(ai("not a reply"))
    cfg = custom_config(gold="y/gold")
    client, traces = build(model, cfg)
    key = "stromnetz-berlin:4.1"
    tolerant(lambda: draft_concept(client, cfg, key=key, text="Z1", legend=GOLD_LEGEND))
    check("gold_draft", model, traces)


def test_infer_lbs() -> None:
    from mkc.extraction.draft import MesskonzeptDraft
    from mkc.extraction.infer import infer_lbs
    from mkc.reference.lbs import load_lbs
    from tests.extraction.test_mkc572_lbs_gaps import draft

    model = fake(ai("not a reply"), ai("still not a reply"))
    client, traces = build(model)
    concept = MesskonzeptDraft.model_validate(draft("d" * 64))
    tolerant(lambda: infer_lbs(client, concept, load_lbs()[:2], scope=None, charge=lambda _: None))
    check("infer_lbs", model, traces)


def test_vision_check() -> None:
    from mkc.extraction.vision_check import check_concepts
    from tests.extraction.test_vision_check import DPI, berlin_pdf, truth

    model = fake(ai("not a reply"))
    client, traces = build(model)
    tolerant(lambda: check_concepts(client, berlin_pdf(), [truth()], dpi=DPI))
    check("vision_check", model, traces)
