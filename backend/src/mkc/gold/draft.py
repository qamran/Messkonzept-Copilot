"""Gold drafts by the `gold_draft` role (MKC-24.2, design 11.1, decisions 29 and 88).

The gold must not copy the extraction model's systematic errors, so `gold_draft` may share
neither the model nor the model family of `extract_vision`. The family is the vendor: the
prefix before `/` in an OpenRouter model id (`google/...`), or the vendor of a direct
provider (`gemini` is Google). The check runs before any model call.

The draft goes through `ModelClient.chat_structured` with `MesskonzeptDraft` as the schema.
The region's text (and its rendered image, when given) and the operator's legend (MKC-30.13,
from `mkc.extraction.legend`, the reader `read_diagram` uses) are untrusted data: they travel
in the user message, each wrapped in a tag as JSON with no `<`, never in the system prompt.
The prompt's text is `backend/prompts/<PROMPT_VERSION>.md` (now `gold_draft.v2`); each
drafted row records it.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from mkc.extraction.diagram import load_prompt, resolve
from mkc.extraction.draft import MesskonzeptDraft
from mkc.extraction.legend import Legend
from mkc.models.client import ModelClient
from mkc.models.config import ModelsConfig
from mkc.models.types import Image, Message, ModelConfigError, ModelError, Provider

DIRECT_VENDORS: dict[Provider, str] = {"gemini": "google", "anthropic": "anthropic", "meta": "meta"}
"""The vendor behind a direct provider (its model ids have no vendor prefix)."""

VENDOR_ALIASES = {"meta-llama": "meta"}
"""OpenRouter's vendor prefixes that name the same vendor as a direct provider."""

PROMPT_VERSION = "gold_draft.v2"
PROMPT_ID = "gold_draft"
"""The prompt file in `backend/prompts`: v1 brought the operator's legend (MKC-30.13), v2 the
user's footnote and inverter rules (MKC-30.14)."""


class NoLegend(ValueError):
    """The document has no legend page: the gold drafter would have to guess which label is a
    meter and which a device (MKC-30.13), so nothing is drafted."""


@dataclass(frozen=True)
class GoldDraft:
    key: str
    payload: dict[str, Any]  # valid as `MesskonzeptDraft`
    drafted_by: str  # `ModelReply.model_id`, "provider:model"
    cost_eur: float
    prompt: str | None = None  # the prompt version (MKC-30.13); stored as `draft_prompt`


def model_family(provider: Provider, model: str) -> str:
    """The vendor of a model: `google` for `openrouter:google/...` and for `gemini:...`."""
    if "/" in model:
        vendor = model.split("/", 1)[0].strip().lower()
    else:
        vendor = DIRECT_VENDORS.get(provider, model.strip().lower())
    return VENDOR_ALIASES.get(vendor, vendor)


def ensure_independent(config: ModelsConfig) -> None:
    """Refuse a `gold_draft` model that is `extract_vision`'s model or of its family."""
    gold = config.roles["gold_draft"]
    extract = config.roles["extract_vision"]
    if (gold.provider, gold.model) == (extract.provider, extract.model):
        raise ModelConfigError(
            f"gold_draft uses the extraction model {gold.provider}:{gold.model} "
            "(same model family); the gold would not be independent (design 11.1)"
        )
    family = model_family(gold.provider, gold.model)
    if family == model_family(extract.provider, extract.model):
        raise ModelConfigError(
            f"gold_draft ({gold.provider}:{gold.model}) and extract_vision "
            f"({extract.provider}:{extract.model}) are the same model family {family!r}; "
            "the gold would not be independent (design 11.1, decision 88)"
        )


def _data(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e")


def user_message(
    instruction: str,
    key: str,
    text: str,
    legend: Legend,
    *,
    document: str | None = None,
    page: int | None = None,
) -> str:
    """The instruction, the concept's facts, the operator's legend and the region's text,
    each tag's content as JSON with `<` and `>` escaped (untrusted data)."""
    facts: dict[str, Any] = {"concept_key": key}
    if document is not None:
        facts["source_document"] = document
    if page is not None:
        facts["source_page"] = page
    entries = {label: entry.model_dump() for label, entry in legend.entries.items()}
    return (
        f"{instruction}\n<concept>{_data(facts)}</concept>\n"
        "The operator's legend (label: wording, meter or device, our code), as data:\n"
        f"<legend>{_data(entries)}</legend>\n"
        f"<pdf_region_text>{_data(text)}</pdf_region_text>"
    )


def draft_concept(
    client: ModelClient,
    config: ModelsConfig,
    *,
    key: str,
    text: str,
    legend: Legend,
    images: Sequence[Image] = (),
    document: str | None = None,
    page: int | None = None,
) -> GoldDraft:
    """One gold draft of `key` from the region's text (and images) and the operator's legend,
    by the `gold_draft` role, with the prompt `PROMPT_VERSION`.

    Raises `ModelConfigError` before any call when the role is not independent, `NoLegend`
    before any call when the legend is empty, and `ModelError` or `ValueError` when the reply
    is not a `MesskonzeptDraft`."""
    ensure_independent(config)
    if not legend.entries:
        raise NoLegend(f"{key}: the document has no legend; nothing drafted (MKC-30.13)")
    load_prompt(PROMPT_VERSION)  # the file must be readable, as before MKC-595.14
    prompt = resolve(client, PROMPT_ID)  # `prompt.version` is stored as `draft_prompt`
    content = user_message(prompt.instruction, key, text, legend, document=document, page=page)
    messages = [
        Message(role="system", content=prompt.system),
        Message(role="user", content=content, images=tuple(images)),
    ]
    reply = client.chat_structured(
        "gold_draft", messages, MesskonzeptDraft, prompt_version=prompt.version
    )
    if reply.parsed is None:
        raise ModelError(f"{reply.model_id} returned no MesskonzeptDraft for {key}")
    payload = MesskonzeptDraft.model_validate(reply.parsed).model_dump(mode="json")
    return GoldDraft(
        key=key,
        payload=payload,
        drafted_by=reply.model_id,
        cost_eur=reply.usage.cost_eur,
        prompt=prompt.version,
    )
