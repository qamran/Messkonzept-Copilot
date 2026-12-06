"""Helpers for the MKC-34 (E6) red tests: a fleet of fake chat models, one per model id.

Pinned interface (assumed by the test agent, 06.12.2026; lane file "Red tests (MKC-34)"):

- `mkc.eval.e6.CANDIDATES_FILE`: the committed candidate list, `eval/e6/candidates.yaml`.
- `mkc.eval.e6.load_candidates(path) -> candidates` with `.split` (`dev`), `.keys` (the
  subset's gold keys) and `.roles` (role -> list of candidates). A candidate has `.provider`,
  `.model`, `.id` (`<provider>:<model>`, the model client's `model_id`) and `.price` (None, or
  USD per million tokens as `input`/`output`, like a `models.yaml` price). A `-contributor`
  model is refused with `ValueError`. YAML layout as `candidates_yaml` writes it.
- `mkc.eval.e6.run_e6(gold, candidates, *, config, make_client, extract, max_eur=None)`
  returns the report (a dict for `mkc.eval.report.write_report`). `gold` is key -> verified
  payload of the subset; `config` the base `ModelsConfig` (never changed); `make_client
  (config, tracers) -> ModelClient` builds the client of one candidate from the overridden
  config; `extract(client, keys) -> {key: draft body}` is the extraction arm (the CLI's runs
  the harness; the tests' fake calls `client.chat("extract_vision", ...)` once per key).

The fakes answer per model id (ruling A3): no network, no key, no live call.
"""

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

from mkc.models.client import ModelClient
from mkc.models.config import ModelsConfig
from mkc.models.replay import ReplayStore
from mkc.models.types import ROLES, Message, ModelMode, Provider
from tests.eval.bench import CASCADE_A, CASCADE_B, G_ON_Z2, as_extracted, concept, key, stated
from tests.extraction.validation import rationale_reply
from tests.models.fakes import FakeChatModel, ai

KEYS = [key("4.4"), key("5.1"), key("7.1")]

GOOD = "openrouter:x/good-reader"
BAD = "gemini:g-bad-reader"
INFER_A = "anthropic:c-infer"
INFER_B = "meta:m-infer"

TOKENS = {GOOD: (100, 20), BAD: (300, 10), INFER_A: (1000, 200), INFER_B: (500, 50)}
PRICES = {GOOD: (1.0, 2.0), BAD: (3.0, 0.0), INFER_A: (1.0, 1.0), INFER_B: (2.0, 1.0)}
"""Input and output tokens per call, and the candidate's price (USD per million tokens)."""


def per_call_eur(model_id: str, eur_per_usd: float = 1.0) -> float:
    (tin, tout), (pin, pout) = TOKENS[model_id], PRICES[model_id]
    return (tin * pin + tout * pout) / 1_000_000 * eur_per_usd


def gold() -> dict[str, dict[str, Any]]:
    """Three verified payloads; each has a stated code, so each is an E2 case too."""
    return {
        key("4.4"): concept("4.4", lbs=[stated(CASCADE_A), stated(CASCADE_B)]),
        key("5.1"): concept("5.1"),
        key("7.1"): concept("7.1"),
    }


def _entry(model_id: str, priced: bool = True) -> dict[str, Any]:
    provider, model = model_id.split(":", 1)
    entry: dict[str, Any] = {"provider": provider, "model": model}
    if priced:
        pin, pout = PRICES[model_id]
        entry["price"] = {"input": pin, "output": pout}
    return entry


def candidates_yaml(
    roles: Mapping[str, Sequence[str]] | None = None,
    keys: Sequence[str] = KEYS,
    *,
    unpriced: Sequence[str] = (),
    split: str = "dev",
) -> str:
    chosen = roles if roles is not None else {"extract_vision": [GOOD, BAD],
                                              "infer_lbs": [INFER_A, INFER_B]}  # fmt: skip
    data = {
        "split": split,
        "keys": list(keys),
        "roles": {r: [_entry(m, m not in unpriced) for m in ms] for r, ms in chosen.items()},
    }
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def write_candidates(path: Path, text: str | None = None) -> Path:
    path.write_text(text if text is not None else candidates_yaml(), encoding="utf-8")
    return path


def base_config() -> ModelsConfig:
    """Every role on `openrouter:a/base`, which no candidate is: a call that reaches it
    means the override did not apply."""
    roles = {role: {"provider": "openrouter", "model": "a/base"} for role in ROLES}
    return ModelsConfig.model_validate(
        {
            "eur_per_usd": 1.0,
            "timeout_seconds": 90,
            "roles": roles,
            "contract_models": {
                "openrouter": "a/base",
                "gemini": "g",
                "anthropic": "c",
                "meta": "m",
            },
            "prices": {
                "openrouter": {"a/base": {"input": 0, "output": 0}},
                "gemini": {"g": {"input": 0, "output": 0}},
                "anthropic": {"c": {"input": 0, "output": 0}},
                "meta": {"m": {"input": 0, "output": 0}},
            },
        }
    )


def _replies(model_id: str) -> list[Any]:
    tin, tout = TOKENS.get(model_id, (1, 1))
    if model_id == GOOD:
        text = "good"
    elif model_id == BAD:
        text = "bad"
    else:
        text = rationale_reply()
    return [ai(text, input_tokens=tin, output_tokens=tout)]


class Fleet:
    """The chat-model factory: one `FakeChatModel` per model id, built on first use."""

    def __init__(self, *, live: bool = True) -> None:
        self.live = live
        self.models: dict[str, FakeChatModel] = {}
        self.built: list[str] = []

    def factory(self, provider: Provider, model: str, timeout: float) -> FakeChatModel:
        model_id = f"{provider}:{model}"
        self.built.append(model_id)
        if not self.live:
            raise AssertionError(f"a provider model was built in replay: {model_id}")
        if model_id not in self.models:
            self.models[model_id] = FakeChatModel(responses=_replies(model_id))
        return self.models[model_id]

    def calls(self, model_id: str) -> int:
        fake = self.models.get(model_id)
        return len(fake.seen) if fake is not None else 0

    def total_calls(self) -> int:
        return sum(len(f.seen) for f in self.models.values())

    def make_client(
        self, mode: ModelMode = "live", store: ReplayStore | None = None
    ) -> Callable[[ModelsConfig, Sequence[Any]], ModelClient]:
        def build(config: ModelsConfig, tracers: Sequence[Any]) -> ModelClient:
            return ModelClient(config, self.factory, mode=mode, store=store, tracers=tracers)

        return build


def fake_extract(payloads: Mapping[str, Mapping[str, Any]]) -> Callable[..., dict[str, Any]]:
    """One `extract_vision` call per key: "good" gives the gold as extracted (exact), any
    other reply a draft without the generator (not exact)."""

    def extract(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        drafts: dict[str, Any] = {}
        for k in keys:
            reply = client.chat("extract_vision", [Message(role="user", content=f"read {k}")])
            body = as_extracted(dict(payloads[k]))
            if reply.text != "good":
                body["components"] = [c for c in body["components"] if c != dict(G_ON_Z2)]
            drafts[k] = body
        return drafts

    return extract
