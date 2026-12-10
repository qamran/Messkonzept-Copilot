"""Provider factory (MKC-13.5): the only module that imports provider packages.

Every chat model gets its key from `Settings` (never the provider's own environment
variable), the configured timeout and no retries of its own: retries belong to the harness,
so faults such as a 429 stay visible to it (E4).
"""

import importlib
from collections.abc import Callable, Sequence
from typing import Any, cast

import anthropic
import httpx
import httpx2
import openai
import openrouter
from langchain_anthropic import ChatAnthropic
from langchain_core.decisions import BaseDecisionModel, Question, State
from langchain_core.exceptions import ModelRateLimitError
from langchain_core.language_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from langchain_openrouter import ChatOpenRouter
from langchain_typesafe import TypeSafeClassifier
from langchain_typesafe.client import TypeSafeAPIError
from openrouter.utils import BackoffStrategy, RetryConfig
from pydantic import JsonValue, SecretStr

from mkc.config import Settings
from mkc.models.client import LOCAL, ChatModelFactory, EmbedCall, EmbedFactory, EmbedProvider
from mkc.models.types import (
    ModelAuthError,
    ModelConfigError,
    ModelError,
    Provider,
    TransientModelError,
)

OPENROUTER_ROUTING = {"data_collection": "deny"}
"""OpenRouter provider preferences: no endpoint that may train on our data. Zero data
retention is no longer asked for (MKC-637, the user, 10.12.2026: "forget the zero data
retention"; decision 298)."""

NO_RETRIES = RetryConfig("none", BackoffStrategy(500, 500, 1.0, 0), False)
"""The OpenRouter SDK retries 5XX with backoff for up to an hour when no retry config is given
(`openrouter/chat.py`), even with `max_retries=0` on the LangChain class. This switches it off."""

META_API_BASE = "https://api.meta.ai/v1"
"""Meta's OpenAI-compatible API (the Llama API at api.llama.com closed on 6 July 2026).
Confirmed by the live contract run of 26.11.2026 (tools, structured output and vision passed)."""

_KEY_SETTING: dict[Provider, tuple[str, str]] = {
    "openrouter": ("openrouter_api_key", "MKC_OPENROUTER_API_KEY"),
    "gemini": ("google_api_key", "MKC_GOOGLE_API_KEY"),
    "anthropic": ("anthropic_api_key", "MKC_ANTHROPIC_API_KEY"),
    "meta": ("meta_api_key", "MKC_META_API_KEY"),
}


def _key(provider: Provider, settings: Settings) -> SecretStr:
    field, env = _KEY_SETTING[provider]
    key: SecretStr = getattr(settings, field)
    if not key.get_secret_value():
        raise ModelConfigError(f"{env} is not set; provider {provider!r} needs it in live mode")
    return key


def build_chat_model(
    provider: Provider,
    model: str,
    settings: Settings,
    timeout: float,
    *,
    http_client: httpx.Client | None = None,
) -> BaseChatModel:
    """The LangChain chat model for one provider and model. `http_client` is a test seam for
    OpenRouter (a mock transport); production leaves it None."""
    key = _key(provider, settings)
    if provider == "openrouter":
        timeout_ms = round(timeout * 1000)  # milliseconds in this package
        chat = ChatOpenRouter(  # type: ignore[call-arg]  # pydantic alias `model`
            model=model,
            api_key=key,
            timeout=timeout_ms,
            max_retries=0,
            openrouter_provider=dict(OPENROUTER_ROUTING),
        )
        chat.client = openrouter.OpenRouter(
            api_key=key.get_secret_value(),
            timeout_ms=timeout_ms,
            retry_config=NO_RETRIES,
            client=http_client,
        )
        return chat
    if provider == "gemini":
        return ChatGoogleGenerativeAI(
            model=model, google_api_key=key, request_timeout=timeout, retries=0
        )
    if provider == "anthropic":
        return ChatAnthropic(model=model, api_key=key, timeout=timeout, max_retries=0)
    return ChatOpenAI(
        model=model, api_key=key, base_url=META_API_BASE, timeout=timeout, max_retries=0
    )


def make_factory(settings: Settings) -> ChatModelFactory:
    def factory(provider: Provider, model: str, timeout: float) -> BaseChatModel:
        return build_chat_model(provider, model, settings, timeout)

    return factory


RATE_LIMIT_WAIT_S = 30.0
"""The wait before retrying a rate limit that names no wait (MKC-635)."""

SETUP_STATUS = frozenset({401, 402})
"""A refused key (401) or no credits left (402): every item would fail the same way, so it is a
setup error that stops the run (MKC-18). A 403 is not here: on OpenRouter it can be a guardrail
or moderation flag on one input, so it fails only that item."""

_TRANSIENT_TYPES: tuple[type[BaseException], ...] = (
    httpx.TransportError,  # timeouts and network errors (the OpenRouter SDK lets them through)
    TimeoutError,
    openai.APIConnectionError,  # includes APITimeoutError (Meta's OpenAI-compatible API)
    anthropic.APIConnectionError,
    ConnectionError,  # MKC-47: the decision model's `TypeSafeAPIConnectionError` is one
)


def classify_error(error: Exception) -> ModelError | None:
    """Our error class for a provider error, or None to pass it on unchanged (MKC-18).

    By duck typing on `status_code` (OpenRouter, OpenAI, Anthropic) or `code` (Google), so a
    new SDK version with new class names still maps: 401 and 402 are `ModelAuthError`; 408,
    429 and 5xx, timeouts and network errors, and a 402 with `Retry-After` (OpenRouter's
    in-flight budget) are `TransientModelError`. Everything else (a 400, a 403, a bug) stays
    as it is and fails the item.
    """
    if isinstance(error, ModelError):
        return None
    status = _status(error)
    name = type(error).__name__
    retry_after = _retry_after(error)
    if status == 402 and retry_after is not None:
        return TransientModelError(f"HTTP 402 ({name})", retry_after)
    if status in SETUP_STATUS:
        return ModelAuthError(f"the provider refused the key or credits: HTTP {status} ({name})")
    if status is None and isinstance(error, ModelRateLimitError):
        # MKC-635: Gemini's 429 (LangChain's GoogleRateLimitError) has no int status; the
        # free tier counts per minute, so wait 30 s unless the provider said otherwise.
        return TransientModelError(
            f"HTTP 429 ({name})", RATE_LIMIT_WAIT_S if retry_after is None else retry_after
        )
    if status in (408, 429) or (status is not None and 500 <= status <= 599):
        return TransientModelError(f"HTTP {status} ({name})", retry_after)
    if isinstance(error, _TRANSIENT_TYPES):
        return TransientModelError(f"{name}: {error}"[:300])
    return None


def _status(error: Exception) -> int | None:
    for attribute in ("status_code", "code"):
        value = getattr(error, attribute, None)
        if isinstance(value, int) and not isinstance(value, bool) and 100 <= value <= 599:
            return value
    return None


def _retry_after(error: Exception) -> float | None:
    """`Retry-After` in seconds from the error's response; a date or junk gives None."""
    milliseconds = getattr(error, "retry_after_ms", None)  # MKC-47: the decision model's 429
    if isinstance(milliseconds, int | float) and milliseconds >= 0:
        return milliseconds / 1000
    response = getattr(error, "raw_response", None) or getattr(error, "response", None)
    headers = getattr(response, "headers", None)
    value = headers.get("retry-after") if headers is not None else None
    try:
        seconds = float(value) if value is not None else None
    except ValueError:
        return None
    return seconds if seconds is not None and seconds >= 0 else None


# MKC-46 (lane C): the decision model.

OPENROUTER_SYSTEM_ONE_BASE = "https://openrouter.ai/api"
"""`TypeSafeClassifier` posts to `{base_url}/v1/systemone`. OpenRouter serves that path for the
TypeSafe SDKs ("System One" in its API spec) next to its Decisions route, so the stock client
works with our key (the MKC-46 spike, 27.11.2026)."""


class _OpenRouterDecisionModel(TypeSafeClassifier):
    """`TypeSafeClassifier` plus our routing (`OPENROUTER_ROUTING`) in every request body, which
    OpenRouter honours on `/v1/systemone` (MKC-46 spike). `langchain-typesafe` is pinned, and
    the request tests catch a change to the overridden `_payload`."""

    def _payload(self, state: State, questions: dict[str, Question]) -> dict[str, JsonValue]:
        payload = super()._payload(state, questions)
        payload["provider"] = cast(dict[str, JsonValue], dict(OPENROUTER_ROUTING))
        return payload


def build_decision_model(
    settings: Settings, *, http_client: httpx2.Client | None = None
) -> BaseDecisionModel:
    """The decision model `settings.decision_model` on OpenRouter, with our OpenRouter key
    (never `TYPESAFE_API_KEY` or `TYPESAFE_BASE_URL`). `http_client` is a test seam (a mock
    transport); production leaves it None."""
    key = _key("openrouter", settings)
    return _OpenRouterDecisionModel(
        model=settings.decision_model,
        api_key=key,
        base_url=OPENROUTER_SYSTEM_ONE_BASE,
        timeout=settings.turn_timeout_seconds,
        client=http_client,
    )


def classify_decision_error(error: Exception) -> ModelError | None:
    """`classify_error` for the decision layer, both backends (MKC-47): transient and auth
    errors as there; any other TypeSafe API error, a refusal among them (it fails the
    library's response validation), is a `DecisionError` with the library's own message (it
    leaves out the body and headers); any other provider error with an HTTP status (a 400,
    403, 404 or 422 from a chat model on the `llm` backend) is a `DecisionError` naming only
    the status and the class. The item fails, no retry; the advisor degrades (decision 97).
    An error without a status (a bug in our code) stays as it is."""
    from mkc.decision.types import DecisionError

    mapped = classify_error(error)
    if mapped is not None:
        return mapped
    if isinstance(error, TypeSafeAPIError):
        return DecisionError(f"the decision model call failed: {error}"[:300])
    status = _status(error)
    if status is not None:
        return DecisionError(f"the decision call failed: HTTP {status} ({type(error).__name__})")
    return None


def decision_http_client(
    *,
    timeout: float,
    on_response: Callable[[httpx2.Response], None],
    transport: httpx2.BaseTransport | None = None,
) -> httpx2.Client:
    """An HTTP client for `build_decision_model` that hands every response to `on_response`
    (MKC-48: E8 reads OpenRouter's `usage.cost`, which `ClassifierResponse` drops).
    `transport` is a test seam (a mock transport)."""
    return httpx2.Client(
        timeout=timeout, transport=transport, event_hooks={"response": [on_response]}
    )


# --- Embeddings (MKC-49) ------------------------------------------------------------------


def build_embed_call(
    provider: EmbedProvider,
    model: str,
    settings: Settings,
    timeout: float,
    *,
    dimensions: int,
    http_client: httpx.Client | None = None,
) -> EmbedCall:
    """An embedding call for one model: texts → (vectors in input order, input tokens).

    OpenRouter only, with the same routing (`OPENROUTER_ROUTING`) and no SDK retries as chat.
    `dimensions` is sent (the model truncates its vectors, Matryoshka style) and checked on
    every vector. `http_client` is a test seam (a mock transport)."""
    if provider != "openrouter":
        raise ModelConfigError(f"embeddings run through OpenRouter only, not {provider!r}")
    key = _key(provider, settings)
    timeout_ms = round(timeout * 1000)
    sdk = openrouter.OpenRouter(
        api_key=key.get_secret_value(),
        timeout_ms=timeout_ms,
        retry_config=NO_RETRIES,
        client=http_client,
    )

    def embed(texts: Sequence[str]) -> tuple[list[list[float]], int]:
        reply = sdk.embeddings.generate(
            model=model,
            input=list(texts),
            dimensions=dimensions,
            encoding_format="float",
            provider=dict(OPENROUTER_ROUTING),  # type: ignore[arg-type]
        )
        if isinstance(reply, str):
            raise ModelError(f"{provider}:{model} answered with a stream, not JSON")
        data = sorted(reply.data, key=lambda d: d.index if d.index is not None else -1)
        if [d.index for d in data] != list(range(len(texts))):
            raise ModelError(f"{provider}:{model} returned {len(data)} vectors for {len(texts)}")
        vectors: list[list[float]] = []
        for item in data:
            if isinstance(item.embedding, str) or len(item.embedding) != dimensions:
                raise ModelError(f"{provider}:{model} returned a vector that is not {dimensions}d")
            vectors.append([float(x) for x in item.embedding])
        if reply.usage is None:
            raise ModelError(f"{provider}:{model} reported no token usage; cost unknown")
        return vectors, reply.usage.prompt_tokens

    return embed


def make_embed_factory(settings: Settings) -> EmbedFactory:
    """The embedding calls of one `EmbeddingClient`. A `LOCAL` model is loaded once, on the
    first call, and kept by this factory (not process-wide)."""
    local: dict[str, Any] = {}

    def factory(provider: EmbedProvider, model: str, dimensions: int, timeout: float) -> EmbedCall:
        if provider == LOCAL:
            if model not in local:
                local[model] = load_local_model(model)
            return local_embed_call(local[model], model, dimensions=dimensions)
        return build_embed_call(provider, model, settings, timeout, dimensions=dimensions)

    return factory


# --- Local embeddings (MKC-58) ---------------------------------------------------------------

LOCAL_PACKAGE = "sentence_transformers"
"""The package of the optional extra `local-embeddings`; never in the image or CI (C-1)."""
LOCAL_INSTALL = "uv sync --extra local-embeddings"


def local_model_class() -> Any:
    """`sentence_transformers.SentenceTransformer`, imported only now (it pulls in torch); a
    `ModelConfigError` with the install command when the extra is not installed."""
    try:
        package = importlib.import_module(LOCAL_PACKAGE)
    except ImportError as error:
        raise ModelConfigError(
            "local embeddings need the optional extra `local-embeddings`: run "
            f"`{LOCAL_INSTALL}` in backend/ (the image and CI do not install it)"
        ) from error
    return package.SentenceTransformer


def load_local_model(model: str) -> Any:
    """The local model, built (and on first use downloaded) by the package. A failed load is
    a setup error: its class only, since a message can carry a path."""
    model_class = local_model_class()
    try:
        return model_class(model)
    except Exception as error:
        raise ModelConfigError(
            f"{LOCAL}:{model} could not be loaded ({type(error).__name__})"
        ) from error


def local_embed_call(encoder: Any, model: str, *, dimensions: int) -> EmbedCall:
    """An `EmbedCall` over a loaded local model: the texts are encoded as given (the caller
    adds any model prefix), normalised, and checked for count and length. No tokens counted:
    a local call costs nothing."""

    def embed(texts: Sequence[str]) -> tuple[list[list[float]], int]:
        rows = encoder.encode(list(texts), normalize_embeddings=True, show_progress_bar=False)
        vectors = [[float(x) for x in row] for row in rows]
        if len(vectors) != len(texts):
            raise ModelError(f"{LOCAL}:{model} returned {len(vectors)} vectors for {len(texts)}")
        if any(len(vector) != dimensions for vector in vectors):
            raise ModelError(f"{LOCAL}:{model} returned a vector that is not {dimensions}d")
        return vectors, 0

    return embed
