"""The default tool registry: the allow-lists of design section 8.1 (MKC-14.2).

Item tools are the only tools the model sees. Run-level operations are harness code; they
are registered here only so they get the same validation and tracing.

The functions are placeholders until a factory makes them real; the owning tickets replace
the rest. A placeholder returns the structured error `not_implemented`; none fakes success.
`fetch_document`, `segment_document` (MKC-21), `extract_text`, `extract_tables` (MKC-22) and
`render_region` (MKC-23) and `read_diagram` (MKC-26) are real when `default_registry` gets a
`DocumentOps`; `save_draft`
and `enqueue_approval` (MKC-23) when it gets `sessions` (or the baseline's memory), and
`commit_record` (MKC-30: a decision id, `mkc.harness.commit.commit_record`) with `sessions`
only. The item
tools read the PDF by the item's document hash; the model never names a document.

`save_draft` writes only its own item's draft, idempotently by (document hash, concept
number), so it has no side effect (decision 53). Harness code runs `enqueue_approval` on its
result (`mkc.harness.loop`); the model never queues anything itself.
"""

from dataclasses import replace
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    FiniteFloat,
    StrictInt,
    model_validator,
)
from sqlalchemy.orm import Session, sessionmaker

from mkc.extraction.draft import ExtractedDraft
from mkc.extraction.operations import DocumentOps
from mkc.harness.baseline import RunMemory, make_memory_enqueue, make_memory_save_draft
from mkc.harness.commit import commit_record
from mkc.harness.drafts import make_enqueue_approval, make_save_draft
from mkc.harness.tools import Tool, ToolEnv, ToolRefused, ToolRegistry, ToolTracer


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _not_bool(value: Any) -> Any:
    if isinstance(value, bool):
        raise ValueError("a number, not a boolean")
    return value


# Strict shapes (MKC-14 finding 10): a page is an int, never `True` or `1.0`; a coordinate is
# a finite number, never a boolean, NaN or inf.
Page = Annotated[StrictInt, Field(ge=1, description="1-based page number")]
Coord = Annotated[FiniteFloat, BeforeValidator(_not_bool)]
# A list of exactly four, not a tuple: a tuple's schema is `prefixItems` without `items`,
# which the Gemini API refuses (MKC-633).
Bbox = Annotated[list[Coord], Field(min_length=4, max_length=4)]
BBOX_DOC = "x0, top, x1, bottom in PDF points from the top left, as in the item's task"


def _check_order(bbox: Bbox | None) -> None:
    if bbox is not None and not (bbox[0] < bbox[2] and bbox[1] < bbox[3]):
        raise ValueError("bbox needs x0 < x1 and top < bottom")


class TextArgs(_Args):
    page: Page
    bbox: Bbox | None = Field(default=None, description=f"{BBOX_DOC}; omitted: the whole page")

    @model_validator(mode="after")
    def _ordered(self) -> "TextArgs":
        _check_order(self.bbox)
        return self


class TablesArgs(_Args):
    kind: Literal["meter_tech", "lbs"]


class RenderArgs(_Args):
    page: Page
    bbox: Bbox = Field(description=f"{BBOX_DOC}; inside the page")
    dpi: StrictInt = Field(ge=1, description="dots per inch, at most the configured cap")

    @model_validator(mode="after")
    def _ordered(self) -> "RenderArgs":
        _check_order(self.bbox)
        return self


class ImageArgs(_Args):
    image_ref: str = Field(min_length=1)


class DraftArgs(_Args):
    draft: dict[str, Any]


class SaveDraftArgs(_Args):
    draft: ExtractedDraft = Field(
        description="the whole concept; keys and source.document come from the harness"
    )


class OperatorArgs(_Args):
    operator_id: str = Field(min_length=1)


class DocumentArgs(_Args):
    document_hash: str = Field(min_length=1)


class DraftIdArgs(_Args):
    draft_id: str = Field(min_length=1)


class DecisionIdArgs(_Args):
    decision_id: str = Field(min_length=1)


def make_commit_record(sessions: sessionmaker[Session]) -> Any:
    """`commit_record` as a run-level operation (MKC-30, decision 53): `{"record_id": id}`.
    The worker's pass calls `mkc.harness.commit` directly; this entry gives the same call
    the registry's validation and tracing."""

    def commit(args: BaseModel, env: ToolEnv) -> Any:
        raw = str(args.model_dump()["decision_id"])
        if not (raw.isascii() and raw.isdigit()):
            raise ToolRefused("invalid_args", f"decision_id {raw!r} is not a decision row id")
        # A refused commit (`CommitRefused`) is `tool_failed`, not a validation failure.
        return {"record_id": commit_record(sessions, int(raw))}

    return commit


def _placeholder(ticket: str) -> Any:
    def not_built(args: BaseModel, env: ToolEnv) -> Any:
        raise NotImplementedError(f"comes in {ticket}")

    return not_built


ITEM_TOOLS: tuple[Tool, ...] = (
    Tool("extract_text", "Title, applications, footnotes, stated LBS codes and, where the"
         " operator prints them, the formulas of one concept region.", TextArgs,
         _placeholder("MKC-22"), side_effect=False, deterministic=True, cacheable=True),
    Tool("extract_tables", "Rows of the document's meter-tech or LBS table. Call it with"
         " meter_tech to fill `meters[].types`; use only the rows that name this concept.",
         TablesArgs,
         _placeholder("MKC-22"), side_effect=False, deterministic=True, cacheable=True),
    Tool("render_region", "Render a page region as an image (DPI capped).", RenderArgs,
         _placeholder("MKC-23"), side_effect=False, deterministic=True, cacheable=True),
    Tool("read_diagram", "Read a diagram image (the image_ref of render_region) into meters"
         " and components; the harness adds the operator's legend. Returns findings: when"
         " `valid` is false, call render_region again on the region at a higher dpi (up to the"
         " cap) and read_diagram on the new image_ref.", ImageArgs,
         _placeholder("MKC-26"), side_effect=False, deterministic=False),
    Tool("validate_draft", "Check a draft against the region's text, the legend, the LBS"
         " table and the LBS structures; returns errors and warnings. When the operator prints"
         " no code for the concept it also returns LBS candidates with a rationale each: put"
         " one into the draft's lbs with provenance inferred, never stated.", DraftArgs,
         _placeholder("MKC-28"), side_effect=False, deterministic=False),
    Tool("save_draft", "Save this item's draft (idempotent).", SaveDraftArgs,
         _placeholder("MKC-23"), side_effect=False, deterministic=False),
)  # fmt: skip

RUN_OPERATIONS: tuple[Tool, ...] = (
    Tool("fetch_document", "Fetch an operator's PDF from its allow-listed URL.", OperatorArgs,
         _placeholder("MKC-21"), side_effect=True, deterministic=False),
    Tool("segment_document", "Split a cached document into concept items.", DocumentArgs,
         _placeholder("MKC-21"), side_effect=False, deterministic=True),
    Tool("enqueue_approval", "Queue a saved draft for human approval.", DraftIdArgs,
         _placeholder("MKC-23"), side_effect=True, deterministic=False),
    Tool("commit_record", "Commit an approved decision's draft to the catalogue.",
         DecisionIdArgs, _placeholder("MKC-30"), side_effect=True, deterministic=False),
)  # fmt: skip


def default_registry(
    tracers: tuple[ToolTracer, ...] = (),
    *,
    sessions: sessionmaker[Session] | None = None,
    approvals: RunMemory | None = None,
    documents: DocumentOps | None = None,
) -> ToolRegistry:
    """The registry of design 8.1. With `sessions`, `save_draft` is the real one (MKC-16.5);
    tools reach the database through a factory like this, never through `ToolEnv`. With
    `approvals` (baseline, durable approvals off), `save_draft` appends to that memory
    instead, with no key (MKC-20, decision 60); the tool and its spec stay the same. With
    `documents`, `fetch_document` and `segment_document` are the real run-level operations
    (MKC-21, decision 64), and `extract_text` and `extract_tables` the real item tools
    (MKC-22), and `render_region` (MKC-23), and `read_diagram` (MKC-26; it answers an error
    while `documents` has no vision client). `enqueue_approval` follows `save_draft`: the
    `approval` table with `sessions`, the memory with `approvals` (MKC-23, decision 83)."""
    real: dict[str, Any] = {}
    if approvals is not None:
        real |= {"save_draft": make_memory_save_draft(approvals),
                 "enqueue_approval": make_memory_enqueue(approvals)}  # fmt: skip
    elif sessions is not None:
        real |= {"save_draft": make_save_draft(sessions),
                 "enqueue_approval": make_enqueue_approval(sessions)}  # fmt: skip
    if sessions is not None:
        real["commit_record"] = make_commit_record(sessions)
    if documents is not None:
        real |= {
            "fetch_document": documents.fetch,
            "segment_document": documents.segment,
            "extract_text": documents.extract_text,
            "extract_tables": documents.extract_tables,
            "render_region": documents.render_region,
            "read_diagram": documents.read_diagram,
            "validate_draft": documents.validate_draft,
        }
    item = tuple(replace(t, fn=real[t.name]) if t.name in real else t for t in ITEM_TOOLS)
    run = tuple(replace(t, fn=real[t.name]) if t.name in real else t for t in RUN_OPERATIONS)
    return ToolRegistry(item=item, run=run, tracers=tracers)
