"""LBS inference inside `validate_draft` (MKC-28, feature 39; decision 94).

`infer_lbs` is no model tool (design 8.1's list is fixed). The candidates come from code:
the draft's topology matched against the object compositions of the Codeliste
(`mkc.extraction.validate.fitting`). One model call (role `infer_lbs`) writes a rationale for
each candidate, with the versioned prompt `infer_lbs.v1.md`; the draft and the structures go
into the user message as data, each inside its own tag as JSON with no `<` or `>`. A code
the reply names that code did not compute is dropped, so the model can't add a candidate.

A reply that is no JSON object with a rationale for every candidate gets exactly one
corrective re-prompt; after a second failure the candidates come back without a rationale
and with the warning `inference_failed`.
"""

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from mkc.extraction.diagram import Prompt, _data, load_prompt, resolve
from mkc.extraction.draft import MesskonzeptDraft
from mkc.models.client import ModelClient, TraceScope
from mkc.models.types import Message, Role
from mkc.reference.lbs import LbsStructure

PROMPT_VERSION = "infer_lbs.v1"
PROMPT_ID = "infer_lbs"
ROLE: Role = "infer_lbs"
DRAFT_KEYS = ("number", "title", "applications", "meters", "components", "footnotes")
OBJECT_KEYS = ("objekt", "funktion", "richtung", "ebene", "anzahl")


@dataclass(frozen=True)
class LbsCandidate:
    """One inferred code: its structure's Bezeichnung, the condition and rationale the model
    wrote for it. Its provenance is always `inferred`."""

    code: str
    bezeichnung: str
    condition: str | None
    rationale: str | None
    provenance: str = "inferred"


def user_text(prompt: Prompt, draft: MesskonzeptDraft, structures: Sequence[LbsStructure]) -> str:
    body = draft.model_dump(mode="json", include=set(DRAFT_KEYS))
    shown = [
        {
            "code": s.code,
            "bezeichnung": s.bezeichnung,
            "objects": [{k: getattr(o, k) for k in OBJECT_KEYS} for o in s.objects],
        }
        for s in structures
    ]
    return "\n\n".join([
        prompt.instruction,
        "The concept as drafted from the operator's document, as data:",
        f"<draft>{_data(body)}</draft>",
        "The candidate structures of the Codeliste, as data:",
        f"<structures>{_data(shown)}</structures>",
    ])  # fmt: skip


def parse_reply(text: str, codes: Sequence[str]) -> dict[str, tuple[str | None, str]]:
    """The reply as {code: (condition, rationale)} for every code of `codes` (a ```json fence
    allowed; codes not in `codes` dropped); ValueError names what failed."""
    fenced = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, re.S)
    try:
        value = json.loads(fenced.group(1) if fenced else text)
    except json.JSONDecodeError as error:
        raise ValueError(f"the reply is not JSON ({error.msg})") from error
    entries = value.get("candidates") if isinstance(value, dict) else None
    if not isinstance(entries, list):
        raise ValueError('the reply is no JSON object with a list "candidates"')
    found: dict[str, tuple[str | None, str]] = {}
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("code") not in codes:
            continue
        rationale, condition = entry.get("rationale"), entry.get("condition")
        if isinstance(rationale, str) and rationale.strip():
            kept = condition.strip() if isinstance(condition, str) and condition.strip() else None
            found[str(entry["code"])] = (kept, rationale.strip())
    missing = [code for code in codes if code not in found]
    if missing:
        raise ValueError(f"no rationale for the candidates {missing}")
    return found


def infer_lbs(
    client: ModelClient,
    draft: MesskonzeptDraft,
    structures: Sequence[LbsStructure],
    *,
    scope: TraceScope | None,
    charge: Callable[[float], None],
) -> tuple[list[LbsCandidate], list[dict[str, Any]]]:
    """The candidates with their rationales, and the warnings of the call."""
    load_prompt(PROMPT_VERSION)  # the file must be readable, as before MKC-595.14
    prompt = resolve(client, PROMPT_ID)
    codes = [s.code for s in structures]
    sent = [Message(role="system", content=prompt.system),
            Message(role="user", content=user_text(prompt, draft, structures))]  # fmt: skip
    for attempt in range(2):
        reply = client.chat(ROLE, sent, scope=scope, prompt_version=prompt.version)
        charge(reply.usage.cost_eur)
        try:
            written = parse_reply(reply.text, codes)
        except ValueError as error:
            if attempt:
                failed = {"code": "inference_failed", "message": f"{error}; the candidates"
                          " have no rationale (after one corrective re-prompt)"}  # fmt: skip
                return [LbsCandidate(s.code, s.bezeichnung, None, None) for s in structures], [
                    failed
                ]
            correction = f"{error}. Reply again with one JSON object as asked."
            correction = correction.replace("<", "\\u003c").replace(">", "\\u003e")  # MKC-437
            sent += [Message(role="assistant", content=reply.text),
                     Message(role="user", content=correction)]  # fmt: skip
            continue
        return [LbsCandidate(s.code, s.bezeichnung, *written[s.code]) for s in structures], []
    raise AssertionError("unreachable")  # pragma: no cover


def as_json(candidates: Sequence[LbsCandidate]) -> list[dict[str, Any]]:
    return [asdict(c) for c in candidates]
