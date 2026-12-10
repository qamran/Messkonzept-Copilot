"""E2: LBS inference with the operator's printed codes masked (MKC-31.3, design 11.4).

The input is the verified gold topology with every printed code removed (coordinator ruling
3): its `lbs` list emptied and each 13-digit code, also printed with spaces, cut from its
text. That measures the inference alone, without extraction errors. The truth is the gold's
`stated` codes; a concept with none is no case.

`infer_lbs` does not rank (decision 94): code computes the structures the topology fits and
the model only writes a rationale for each. So E2 scores the candidate set as it is
(coordinator ruling 2, decision 106), and invents no ranking:

- top-1: the set is exactly the printed codes;
- top-2: a printed code is in a set of at most 2;
- recall: a printed code is in the set, whatever its size;
- the mean set size.

The model call adds rationales and spend; it changes no score.
"""

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, cast

from mkc.extraction import infer, validate
from mkc.extraction.draft import MesskonzeptDraft
from mkc.models.client import ModelClient, TraceScope
from mkc.models.prompt_catalog import ResolvedPrompt
from mkc.models.types import Message, ModelReply, Role
from mkc.reference.lbs import load_lbs

Infer = Callable[[MesskonzeptDraft], Sequence[str]]

_CODE = re.compile(r"(?<![0-9])[0-9](?:\s*[0-9]){12}(?![0-9])")
"""13 digits, with any whitespace between them (`9992 00000 013 3`)."""


def _strip_codes(value: Any) -> Any:
    if isinstance(value, str):
        return _CODE.sub("", value)
    if isinstance(value, list):
        return [_strip_codes(v) for v in value]
    if isinstance(value, dict):
        return {k: _strip_codes(v) for k, v in value.items()}
    return value


def mask_printed_codes(payload: Mapping[str, Any]) -> dict[str, Any]:
    """The payload with `lbs` emptied and every 13-digit code removed from its text."""
    masked: dict[str, Any] = _strip_codes({k: v for k, v in payload.items() if k != "lbs"})
    masked["lbs"] = []
    return masked


@dataclass(frozen=True)
class E2Case:
    key: str
    draft: MesskonzeptDraft
    truth: frozenset[str]


@dataclass(frozen=True)
class E2CaseResult:
    key: str
    candidates: list[str]
    truth: list[str]
    passed: bool  # top-1
    top2: bool
    found: bool  # a printed code is among the candidates


@dataclass(frozen=True)
class E2Result:
    cases: list[E2CaseResult]
    top1: float | None
    top2: float | None
    recall: float | None
    mean_set_size: float | None


def e2_cases(gold: Mapping[str, Mapping[str, Any]]) -> list[E2Case]:
    """One case per gold key with at least one stated code, its draft masked."""
    cases = []
    for key, payload in gold.items():
        truth = frozenset(
            str(e["code"]) for e in payload.get("lbs") or [] if e.get("provenance") == "stated"
        )
        if truth:
            draft = MesskonzeptDraft.model_validate(mask_printed_codes(payload))
            cases.append(E2Case(key=key, draft=draft, truth=truth))
    return cases


def _rate(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None


def run_e2(cases: Sequence[E2Case], infer_codes: Infer) -> E2Result:
    """Each case's candidate set against its printed codes."""
    results = []
    for case in cases:
        candidates = list(dict.fromkeys(infer_codes(case.draft)))
        chosen = set(candidates)
        found = bool(chosen & case.truth)
        results.append(
            E2CaseResult(
                key=case.key,
                candidates=candidates,
                truth=sorted(case.truth),
                passed=chosen == case.truth,
                top2=found and len(chosen) <= 2,
                found=found,
            )
        )
    return E2Result(
        cases=results,
        top1=_rate([r.passed for r in results]),
        top2=_rate([r.top2 for r in results]),
        recall=_rate([r.found for r in results]),
        mean_set_size=_rate([len(r.candidates) for r in results]),
    )


@dataclass
class _Recording:
    """The client `infer_lbs` calls, recording each reply's model id and cost."""

    client: ModelClient
    models: list[str] = field(default_factory=list)
    spend: Decimal = Decimal(0)

    def prompt(self, prompt_id: str) -> ResolvedPrompt:
        return self.client.prompt(prompt_id)

    def chat(
        self,
        role: Role,
        messages: Sequence[Message],
        *,
        scope: TraceScope | None = None,
        prompt_version: str | None = None,
    ) -> ModelReply:
        reply = self.client.chat(role, messages, scope=scope, prompt_version=prompt_version)
        if reply.model_id not in self.models:
            self.models.append(reply.model_id)
        self.spend += Decimal(str(reply.usage.cost_eur)).quantize(Decimal("0.000001"))
        return reply


class ModelInfer:
    """`infer` through `infer_lbs`: the candidates from code (`validate.fitting`, as
    `validate_draft` computes them), the rationales from the model (role `infer_lbs`)."""

    def __init__(self, client: ModelClient) -> None:
        self._recording = _Recording(client)
        self.prompt_version = client.prompt(infer.PROMPT_ID).version
        """The version `infer_lbs` sends (MKC-595.14: a stored edit's `infer_lbs.db<n>`)."""

    @property
    def models(self) -> list[str]:
        return list(self._recording.models)

    @property
    def spend_eur(self) -> Decimal:
        return self._recording.spend

    def __call__(self, draft: MesskonzeptDraft) -> list[str]:
        return [c.code for c in self.answer(draft)]

    def answer(self, draft: MesskonzeptDraft) -> list[infer.LbsCandidate]:
        """The inferred codes with their rationales (MKC-620.1: E6 keeps them for the judge)."""
        if validate.wiring(draft)[0]:
            return []
        fitting = [s for s in load_lbs() if validate.fitting(draft, s)]
        if not fitting:
            return []
        client = cast(ModelClient, self._recording)
        candidates, _ = infer.infer_lbs(client, draft, fitting, scope=None, charge=lambda _: None)
        return list(candidates)


def model_infer(client: ModelClient) -> ModelInfer:
    return ModelInfer(client)
