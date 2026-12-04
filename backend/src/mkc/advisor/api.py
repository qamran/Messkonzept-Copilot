"""Advisor routes (MKC-36): site facts from free text and the follow-up questions.

Any signed-in user may call them; the routes are plain `def` because the model call blocks.

MKC-37 (decisions 108 to 110): the rule table, admin only: `GET /api/advisor/rules` lists
every row; `POST /api/advisor/rules/{rule_id}` verifies a `needs_review` row (409 otherwise);
`POST /api/advisor/rules/{rule_id}/review` sends a `machine_verified` row back to review.
`GET /api/advisor/lbs` gives any signed-in user the Codeliste structures for the form.

MKC-38 (decision 111): `POST /api/advisor/recommend` (any signed-in user, body `SiteFacts`)
returns the `Recommendation` after `check_citations`; a failed check is a 500, never the
recommendation. The recommendation itself needs no model client (rules and the catalogue).

MKC-51 and MKC-367 (decisions 128, 135 and 136): when a concept is recommended, the route
attaches the legal reasons. Their model calls are one query embedding and up to three
guard decisions (the injection guard), under one overall deadline
(`MKC_LEGAL_REASONS_DEADLINE_SECONDS`) in a bounded pool with their own session; an expired
deadline or a busy pool gives `unavailable`, never a slower recommendation. Without a
recommended concept `legal_reasons` is null and no model is asked.
"""

import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session, sessionmaker

from mkc.advisor.explain import CitationError, Recommendation, recommend_site
from mkc.advisor.facts import MAX_TEXT_CHARS, SiteFacts, extract_facts
from mkc.advisor.match import site_questions
from mkc.advisor.questions import Question
from mkc.advisor.rules import (
    NotReviewableError,
    Rule,
    RuleBody,
    UnknownRuleError,
    lbs_path,
    load_rules,
    send_to_review,
    verify_rule,
)
from mkc.api.auth import User, require_admin, require_user
from mkc.api.embedder import get_query_embedder  # MKC-51
from mkc.config import Settings, get_settings
from mkc.db.session import get_engine
from mkc.decision.client import DecisionClient
from mkc.models.client import ModelClient
from mkc.models.types import ModelError
from mkc.rag.answer import legal_reasons_within  # MKC-51, MKC-367
from mkc.rag.embeddings import QueryEmbedder  # MKC-51
from mkc.reference.lbs import load_lbs

log = logging.getLogger("mkc.advisor")

UNAVAILABLE = "The fact extraction is unavailable"
CITATION_FAILED = "The recommendation failed its citation check"

router = APIRouter(prefix="/api/advisor", tags=["advisor"])


class FactsRequest(BaseModel):
    text: str = Field(max_length=MAX_TEXT_CHARS)
    operator_id: str = Field(min_length=1)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, text: str) -> str:
        if not text.strip():
            raise ValueError("the site description is empty")
        return text


def _unavailable(error: ModelError) -> HTTPException:
    # The class name only: provider messages can carry request details.
    log.error("advisor model call failed: %s", type(error).__name__)
    return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=UNAVAILABLE)


def get_model_client(settings: Annotated[Settings, Depends(get_settings)]) -> ModelClient:
    """FastAPI dependency: the configured client (tests replace it); 503 if misconfigured."""
    try:
        return ModelClient.from_settings(settings)
    except ModelError as error:
        raise _unavailable(error) from None


def get_decision_client(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> DecisionClient | None:
    """FastAPI dependency (MKC-47): the configured decision backend, with its own model
    client (never the facts call's). A misconfigured backend gives None, so the route
    degrades to `unchecked` instead of failing (decision 97).

    The decision path follows the model path: when `get_model_client` is replaced (a test's
    fake) and this dependency is not, it gives None too, so a test can never reach a real
    provider through the decisions, even with a key in the environment."""
    if get_model_client in request.app.dependency_overrides:
        return None
    try:
        return DecisionClient.from_settings(settings)
    except ModelError as error:
        log.warning("advisor decision client unavailable: %s", type(error).__name__)
        return None


@router.post("/facts")
def facts(
    body: FactsRequest,
    _user: Annotated[User, Depends(require_user)],
    client: Annotated[ModelClient, Depends(get_model_client)],
    decisions: Annotated[DecisionClient | None, Depends(get_decision_client)],
) -> SiteFacts:
    try:
        return extract_facts(body.text, body.operator_id, client, decisions=decisions)
    except ModelError as error:
        raise _unavailable(error) from None


# --- MKC-37: the rule table (admin) ---------------------------------------------------------


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one transaction per request, committed when the route returns."""
    with sessionmaker(get_engine()).begin() as session:
        yield session


Db = Annotated[Session, Depends(get_session)]


@router.post("/questions")
def questions(
    body: SiteFacts, _user: Annotated[User, Depends(require_user)], session: Db
) -> list[Question]:
    """MKC-317 (decision 121): the plant count and the delimitation only when a concept of
    the operator depends on them; the database is read only for those (`site_questions`)."""
    return site_questions(session, body)


Admin = Annotated[User, Depends(require_admin)]


class LbsOption(BaseModel):
    code: str
    bezeichnung: str


def _rule_error(error: UnknownRuleError | NotReviewableError) -> HTTPException:
    if isinstance(error, UnknownRuleError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No such rule")
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))


@router.get("/rules")
def rules(_admin: Admin, session: Db) -> list[Rule]:
    return load_rules(session)


@router.post("/rules/{rule_id}")
def verify(rule_id: str, body: RuleBody, admin: Admin, session: Db) -> Rule:
    try:
        return verify_rule(session, rule_id, body, admin.id, datetime.now(UTC))
    except (UnknownRuleError, NotReviewableError) as error:
        raise _rule_error(error) from None


@router.post("/rules/{rule_id}/review")
def review(rule_id: str, admin: Admin, session: Db) -> Rule:
    try:
        return send_to_review(session, rule_id, admin.id, datetime.now(UTC))
    except (UnknownRuleError, NotReviewableError) as error:
        raise _rule_error(error) from None


@router.get("/lbs")
def lbs(_user: Annotated[User, Depends(require_user)]) -> list[LbsOption]:
    return [LbsOption(code=s.code, bezeichnung=s.bezeichnung) for s in load_lbs(lbs_path())]


# --- MKC-38: the recommendation -------------------------------------------------------------


@router.post("/recommend")
def recommendation(
    body: SiteFacts,
    _user: Annotated[User, Depends(require_user)],
    session: Db,
    embedder: Annotated[QueryEmbedder | None, Depends(get_query_embedder)],  # MKC-51
    decisions: Annotated[DecisionClient | None, Depends(get_decision_client)],  # MKC-51
    settings: Annotated[Settings, Depends(get_settings)],  # MKC-367
) -> Recommendation:
    try:
        rec = recommend_site(session, body)
    except CitationError as error:
        log.error("advisor recommendation failed its citation check: %s", error)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=CITATION_FAILED
        ) from None
    if not rec.concepts:  # MKC-367: no recommended concept, no search (decision 136)
        return rec
    legal = legal_reasons_within(  # MKC-51, MKC-367: the deadline (decision 135)
        session.get_bind(),
        body,
        embedder=embedder,
        decisions=decisions,
        deadline=settings.legal_reasons_deadline_seconds,
        min_cosine=settings.rag_min_cosine,
        record_keys=[c.record_key for c in rec.concepts],  # MKC-394: the concepts (decision 192)
    )
    return rec.model_copy(update={"legal_reasons": legal})  # MKC-51
