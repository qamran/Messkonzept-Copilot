"""ORM models. Each table also has an Alembic migration; a test checks they match."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from mkc.db.base import Base

BACKUP_STATES = ("running", "ok", "failed")


class BackupRun(Base):
    """One run of `mkc-backup` (MKC-11): written at the start, updated at the end.

    A run that stays `running` was killed; the status endpoint reports it as stale.
    """

    __tablename__ = "backup_runs"
    __table_args__ = (
        CheckConstraint("state IN ('running', 'ok', 'failed')", name="ck_backup_runs_state"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    state: Mapped[str] = mapped_column(String(16))
    # The object's name in the bucket (never the upload link).
    object_name: Mapped[str | None] = mapped_column(Text)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    # Error class and a short message with secrets removed.
    error: Mapped[str | None] = mapped_column(Text)


class LbsStructureRow(Base):
    """One Lokationsbündelstruktur from the BDEW Codeliste (MKC-12): reference data.

    Loaded by `mkc-load-lbs` from the file `lbs_path()` names (MKC-523). No code reads the
    table yet, so it stays empty in production (decision 50). `objects` is the list of
    object positions; `source` is the document URL with the page; `version` names the edition.
    """

    __tablename__ = "lbs_structure"

    code: Mapped[str] = mapped_column(String(13), primary_key=True)
    bezeichnung: Mapped[str] = mapped_column(Text)
    objects: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    source: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(Text)


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def _updated() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Run(Base):
    """One extraction run (MKC-15). `state` is a `RunState`; change it only via `transition`."""

    __tablename__ = "run"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    state: Mapped[str] = mapped_column(String(32))
    # Which run-level limit stopped the run (MKC-18); None unless `state` is `stopped`.
    stop_reason: Mapped[str | None] = mapped_column(Text)
    # The worker that holds the run and until when, by the database clock (MKC-17,
    # decision 57). Both None when the run is free.
    lease_owner: Mapped[str | None] = mapped_column(Text)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When `process_run` first worked on the run, by the database clock; the wall-time limit
    # counts from here (MKC-18, decision 58).
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The run's Langfuse trace: 32 random hex digits, set once (MKC-19, decision 59).
    trace_id: Mapped[str | None] = mapped_column(Text)
    # `full` or `baseline` (`HarnessMode`), set when the run is created (MKC-20, decision 60).
    mode: Mapped[str] = mapped_column(String(16), server_default="full")
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class Item(Base):
    """One concept of one document: the unit the item loop works on (MKC-15).

    `task` holds what the model is told (operator, concept key, region). `state` is an
    `ItemState`; change it only via `transition`.
    """

    __tablename__ = "item"
    __table_args__ = (
        UniqueConstraint("run_id", "concept_key", name="uq_item_run_concept"),
        Index("ix_item_run_state", "run_id", "state"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    run_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("run.id"))
    concept_key: Mapped[str] = mapped_column(Text)
    document_hash: Mapped[str] = mapped_column(Text)
    task: Mapped[dict[str, Any]] = mapped_column(JSONB)
    state: Mapped[str] = mapped_column(String(32))
    # Why the item failed, e.g. `step_limit`; None unless `state` is `failed`.
    failure_reason: Mapped[str | None] = mapped_column(Text)
    # Resumes since the last stored turn; over `MKC_ITEM_MAX_RESUMES` the item fails with
    # `resume_limit` (MKC-18, decision 58).
    attempts_without_progress: Mapped[int] = mapped_column(Integer, server_default="0")
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class Turn(Base):
    """One step of the item loop: the assistant message and the results of its tool calls."""

    __tablename__ = "turn"
    __table_args__ = (UniqueConstraint("item_id", "number", name="uq_turn_item_number"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    item_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("item.id"))
    number: Mapped[int] = mapped_column(Integer)
    assistant: Mapped[dict[str, Any]] = mapped_column(JSONB)
    tool_results: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    cost_eur: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    created_at: Mapped[datetime] = _created()


class Blob(Base):
    """A large tool output, addressed by its sha256 (MKC-16.2, decision 56)."""

    __tablename__ = "blob"

    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    size: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = _created()


class ToolCacheRow(Base):
    """One cached `ok` result of a deterministic document tool (MKC-16.4, decision 56)."""

    __tablename__ = "tool_cache"
    __table_args__ = (
        UniqueConstraint(
            "tool", "code_version", "args_hash", "document_hash", name="uq_tool_cache_key"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    tool: Mapped[str] = mapped_column(Text)
    code_version: Mapped[str] = mapped_column(Text)
    args_hash: Mapped[str] = mapped_column(String(64))
    document_hash: Mapped[str] = mapped_column(Text)
    data: Mapped[Any] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = _created()


class Draft(Base):
    """One item's saved draft, unique by (document hash, concept key) (MKC-16.5)."""

    __tablename__ = "draft"
    __table_args__ = (UniqueConstraint("document_hash", "concept_key", name="uq_draft_record_key"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    document_hash: Mapped[str] = mapped_column(Text)
    concept_key: Mapped[str] = mapped_column(Text)
    item_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("item.id"))
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class RunLog(Base):
    """One traced event of a run: a model call attempt, a tool call, a stop or an outage
    (MKC-19, decision 59). The same record goes to Langfuse. No foreign keys (migration 0010).
    """

    __tablename__ = "run_log"
    __table_args__ = (Index("ix_run_log_run_id_id", "run_id", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    run_id: Mapped[int] = mapped_column(BigInteger)
    item_id: Mapped[int | None] = mapped_column(BigInteger)
    step: Mapped[int | None] = mapped_column(Integer)
    # `model`, `tool`, `stop` or `outage`
    kind: Mapped[str] = mapped_column(String(16))
    # the model id, the tool name or the stop reason
    name: Mapped[str] = mapped_column(Text)
    ok: Mapped[bool] = mapped_column(Boolean)
    error: Mapped[str | None] = mapped_column(Text)
    # `live`, `record` or `replay` for a model call; spend sums take `live` and `record` (the
    # billed calls, decision 172; MKC-457)
    mode: Mapped[str | None] = mapped_column(String(16))
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    cost_eur: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --- MKC-21: operators and their fetched documents (decisions 62 and 63) ---


class Operator(Base):
    """One grid operator from `backend/data/operators.yaml`, upserted on every fetch.

    `edition` is the number of the operator's latest `source_document` (0 before a fetch).
    """

    __tablename__ = "operator"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    voltage_level: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    edition: Mapped[int] = mapped_column(Integer, server_default="0")
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class SourceDocument(Base):
    """One edition of an operator's catalogue. The PDF itself is only in Storage, under the
    ref `blob:sha256:<sha256>`; Postgres keeps no bytes. A different hash than the latest
    edition's is a new edition, never an overwrite (decision 62)."""

    __tablename__ = "source_document"
    __table_args__ = (
        UniqueConstraint("operator_id", "edition", name="uq_source_document_edition"),
        Index("ix_source_document_sha256", "sha256"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    operator_id: Mapped[str] = mapped_column(Text, ForeignKey("operator.id"))
    edition: Mapped[int] = mapped_column(Integer)
    url: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    page_count: Mapped[int] = mapped_column(Integer)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# --- MKC-49: the RAG corpus (lane D) ------------------------------------------------------
# Imported here, not at the top, so this block stays self-contained for parallel lanes.

from sqlalchemy import Computed  # noqa: E402
from sqlalchemy.dialects.postgresql import TSVECTOR  # noqa: E402
from sqlalchemy.dialects.postgresql import base as postgresql_base  # noqa: E402
from sqlalchemy.sql.elements import ColumnElement  # noqa: E402
from sqlalchemy.types import UserDefinedType  # noqa: E402

from mkc.rag.embeddings import EMBEDDING  # noqa: E402


class Vector(UserDefinedType[list[float]]):
    """pgvector's `vector(n)`, sent and read as its text form `[x,y,…]` (no extra package)."""

    cache_ok = True

    def __init__(self, dim: int | None = None) -> None:
        self.dim = dim  # None only when reflected (the database knows the dimension)

    def get_col_spec(self, **kw: Any) -> str:
        return "vector" if self.dim is None else f"vector({self.dim})"

    def bind_expression(self, bindvalue: Any) -> ColumnElement[Any]:
        return func.cast(bindvalue, self)

    def bind_processor(self, dialect: Any) -> Any:
        def process(value: list[float] | None) -> str | None:
            return None if value is None else "[" + ",".join(repr(float(x)) for x in value) + "]"

        return process

    def result_processor(self, dialect: Any, coltype: Any) -> Any:
        def process(value: str | None) -> list[float] | None:
            return None if value is None else [float(x) for x in value.strip("[]").split(",")]

        return process


postgresql_base.ischema_names["vector"] = Vector  # reflection knows the type, no warning


class CorpusDocument(Base):
    """One source of the narrow corpus (MKC-49, feature 69): metadata from
    `backend/data/corpus_sources.yaml`, unique by `source_id`. No text: that is in `chunk`."""

    __tablename__ = "corpus_document"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    source_id: Mapped[str] = mapped_column(Text, unique=True)
    title: Mapped[str] = mapped_column(Text)
    # `law`, `bnetza_decision` or `operator_text`
    source_type: Mapped[str] = mapped_column(String(32))
    url: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(Text)
    # `official` or `restricted`
    licence: Mapped[str] = mapped_column(String(16))
    loaded_at: Mapped[datetime] = _created()


class Chunk(Base):
    """One chunk of a corpus document (MKC-49, feature 70): its text, its reference
    (`§ 14a Abs. 1`), its embedding and its German full-text vector (generated)."""

    __tablename__ = "chunk"
    __table_args__ = (
        UniqueConstraint("document_id", "ordinal", name="uq_chunk_document_ordinal"),
        Index("ix_chunk_tsv", "tsv", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    document_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("corpus_document.id", ondelete="CASCADE")
    )
    ordinal: Mapped[int] = mapped_column(Integer)
    source_ref: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING.dim))
    tsv: Mapped[Any] = mapped_column(
        TSVECTOR, Computed("to_tsvector('german'::regconfig, text)", persisted=True)
    )


# --- MKC-23: the approval queue (lane A, decision 83) -------------------------------------


class Approval(Base):
    """A saved draft queued for human approval (MKC-23.3): one row per draft, written by the
    harness's `enqueue_approval`, never by `save_draft` (decision 53). A later save of the
    same key while it waits keeps this row and points it at the newest item. The human
    decisions are rows of `review_decision` (MKC-29, migration 0016)."""

    __tablename__ = "approval"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    draft_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("draft.id"), unique=True)
    item_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("item.id"))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


# --- MKC-24: gold items (lane A2, decisions 75, 88, 89) -----------------------------------


class GoldItem(Base):
    """One gold item with its provenance (MKC-24.2, design 11.1): who drafted it, who verified
    it, blind or not. A key has at most one drafted item (`blind` false) and one blind label
    (`blind` true, never a drafter) of each kind, so blind labels can be compared with the
    verified drafts (decision 89). `split` is the key's side in `gold_split.yaml`."""

    __tablename__ = "gold_item"
    __table_args__ = (
        UniqueConstraint("kind", "key", "blind", name="uq_gold_item_kind_key_blind"),
        CheckConstraint("split IN ('dev', 'test')", name="ck_gold_item_split"),
        CheckConstraint("NOT blind OR drafted_by IS NULL", name="ck_gold_item_blind_no_drafter"),
        CheckConstraint(
            "(second_payload IS NULL) = (second_drafted_by IS NULL)"
            " AND (NOT blind OR second_payload IS NULL)",
            name="ck_gold_item_second_opinion",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))  # `concept` now; scenarios come with E3
    key: Mapped[str] = mapped_column(Text)
    split: Mapped[str] = mapped_column(String(8))
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    drafted_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    blind: Mapped[bool] = mapped_column(Boolean)
    # MKC-30.12 (migration 0018): another gold drafter's reading of a drafted item, shown as
    # hints in the Gold check; never the item's payload, drafter or verifier.
    second_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    second_drafted_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    # MKC-30.13 (migration 0019): the prompt version of a gold draft; null before the legend.
    draft_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


# --- MKC-29: the human decisions on queued drafts (lane A, decision 99) -------------------


class ReviewDecision(Base):
    """One successful decision on a queued draft (MKC-29.1): approve, edit or reject, by a
    reviewer (the Clerk `sub` only). The idempotency key is unique: a replay of the same
    request gets `status_code` and `response` back and changes nothing (migration 0016)."""

    __tablename__ = "review_decision"
    __table_args__ = (
        Index("ix_review_decision_idempotency_key", "idempotency_key", unique=True),
        Index("ix_review_decision_draft_id", "draft_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(Text)
    draft_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("draft.id"))
    item_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("item.id"))
    action: Mapped[str] = mapped_column(String(16))  # `approve`, `edit` or `reject`
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Why the reviewer approved despite `validate_draft` errors (decision 93 (4)).
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    # sha256 of the request (draft, action, reason, edited body, override, If-Match).
    request_hash: Mapped[str] = mapped_column(String(64))
    # sha256 of the draft body the decision approved or rejected.
    body_hash: Mapped[str] = mapped_column(String(64))
    status_code: Mapped[int] = mapped_column(Integer)
    response: Mapped[dict[str, Any]] = mapped_column(JSONB)
    decided_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()


# --- MKC-30: the approved catalogue (lane A, decisions 56 and 102) ------------------------


class Messkonzept(Base):
    """One approved Messkonzept record: the catalogue (MKC-30.1, feature 41). One record per
    record key (document hash, concept key; decision 56). `body` is the approved
    `MesskonzeptDraft` JSON and `body_hash` its `mkc.harness.drafts.body_hash`. A committed
    record names its item and decision; an imported one (`mkc catalogue import`, a restore)
    has neither. Lane B's advisor (MKC-37) reads this table."""

    __tablename__ = "messkonzept"
    __table_args__ = (
        UniqueConstraint("document_hash", "concept_key", name="uq_messkonzept_record_key"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    document_hash: Mapped[str] = mapped_column(Text)
    concept_key: Mapped[str] = mapped_column(Text)
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    body_hash: Mapped[str] = mapped_column(String(64))
    approved_by: Mapped[str] = mapped_column(Text)  # the decision's `decided_by` (Clerk `sub`)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    item_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("item.id"), nullable=True)
    decision_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("review_decision.id"), nullable=True
    )
    committed_at: Mapped[datetime] = _created()


# --- MKC-37: the advisor's rule table (lane B, decisions 108 to 110) ----------------------

RULE_STATUSES = ("derived", "machine_verified", "needs_review", "human_verified")


class AdvisorRule(Base):
    """One rule row of the advisor (MKC-37, `mkc.advisor.rules.Rule`). `body` is the
    reviewable `RuleBody` (title, when, lbs, concept), `provenance` its sources, models and
    citation. `verified_*` is set only on a human-verified row, `review_requested_*` when an
    admin sent a machine-verified row back to review (decision 110)."""

    __tablename__ = "advisor_rule"
    __table_args__ = (
        CheckConstraint(
            "status IN ('derived', 'machine_verified', 'needs_review', 'human_verified')",
            name="ck_advisor_rule_status",
        ),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    concept_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16))
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    provenance: Mapped[dict[str, Any]] = mapped_column(JSONB)
    verified_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    edited: Mapped[bool] = mapped_column(Boolean, default=False)
    review_requested_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = _updated()


# --- MKC-288: the earlier bodies of revised catalogue records (lane A, decisions 139 to 141)


class MesskonzeptRevision(Base):
    """One replaced catalogue row (MKC-288): a revision copies the `messkonzept` row here
    before it updates that row in place (decision 56: one row per record key), with who
    revised it and when. Nothing is deleted. Decision 139: this table alone holds the
    revision; it writes no `review_decision` row."""

    __tablename__ = "messkonzept_revision"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    record_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("messkonzept.id"), index=True)
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    body_hash: Mapped[str] = mapped_column(String(64))
    approved_by: Mapped[str] = mapped_column(Text)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    item_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("item.id"), nullable=True)
    decision_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("review_decision.id"), nullable=True
    )
    committed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revised_by: Mapped[str] = mapped_column(Text)  # the reviser's Clerk `sub`
    revised_at: Mapped[datetime] = _created()


# --- MKC-595.14: the "Models and prompts" page's stored versions (decision 287) -------------


class ModelSetting(Base):
    """One stored version of a role's model or a prompt's editable part (MKC-595.14).

    Append-only: a change adds a row, a reset adds a row with `reset` true and no `value`
    (back to the file default); no row is updated or deleted. The newest row per (`kind`,
    `key`) wins; none means the file default."""

    __tablename__ = "model_setting"
    __table_args__ = (
        CheckConstraint("kind in ('role', 'prompt')", name="ck_model_setting_kind"),
        Index("ix_model_setting_kind_key", "kind", "key"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    key: Mapped[str] = mapped_column(Text)
    value: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    reset: Mapped[bool] = mapped_column(Boolean)
    reason: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)  # the admin's Clerk `sub`
    created_at: Mapped[datetime] = _created()


class DecisionCheck(Base):
    """A stored decision check of the review queue (MKC-617, decision 293): its result, keyed
    by the sha256 of its kind, backend, `decide` model setting and exact input."""

    __tablename__ = "decision_check"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    result: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _created()
