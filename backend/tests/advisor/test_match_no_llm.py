"""MKC-37 success criterion: the matcher calls no LLM (asserted two ways).

1. Statically: `mkc.advisor.match`, `mkc.advisor.rules` and `mkc.advisor.derive` import
   nothing from the model, decision or RAG layers or the drafting module, nor any LLM or HTTP
   library (`mkc.advisor.facts` is allowed for the `SiteFacts` types).
2. At runtime: every model, embedding and decision client entry point raises; every dev
   scenario still matches.
"""

import ast
import importlib
from pathlib import Path

import pytest

from mkc.advisor.match import match
from tests.advisor.scenarios import CATALOGUE, DEV_SCENARIOS, OPERATOR, RULES

MODULES = ("mkc.advisor.match", "mkc.advisor.rules", "mkc.advisor.derive")
FORBIDDEN = (
    "mkc.models",
    "mkc.decision",
    "mkc.rag",
    "mkc.advisor.api",
    "mkc.advisor.drafting",
    "langchain",
    "langchain_core",
    "openai",
    "anthropic",
    "google",
    "httpx",
    "requests",
)


def _imports(module: str) -> list[str]:
    source = Path(importlib.import_module(module).__file__ or "").read_text(encoding="utf-8")
    names: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


@pytest.mark.parametrize("module", MODULES)
def test_matcher_modules_import_no_model_layer(module: str) -> None:
    bad = [
        name
        for name in _imports(module)
        if any(name == f or name.startswith(f + ".") for f in FORBIDDEN)
    ]
    assert bad == [], f"{module} imports {bad}"


def test_matcher_calls_no_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.decision.client import DecisionClient
    from mkc.models.client import EmbeddingClient, ModelClient

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the matcher called a model")

    for name in ("chat", "chat_with_tools", "vision", "chat_structured", "_call"):
        monkeypatch.setattr(ModelClient, name, refuse)
    monkeypatch.setattr(EmbeddingClient, "embed", refuse)
    for name in ("decide", "noul", "choice", "score"):
        monkeypatch.setattr(DecisionClient, name, refuse)

    for _name, site, status, _numbers in DEV_SCENARIOS:
        assert match(site, OPERATOR, rules=RULES, concepts=CATALOGUE).status == status
