"""`POST /api/advisor/why` (MKC-51, feature 73, decision 127): "ask why" on a recommendation.

Recommendations are not stored, so the request is stateless: `{record_key, question}`. The
server loads the approved record itself, so nothing the client sends is ever a source. Any
signed-in user; plain `def` because the model call blocks.

- 404: no approved record with that key. 422: a blank or over-long question, a missing or
  extra field. 401: no token.
- 503 when the search or the answer cannot run (no embedder or one that cannot be built, a
  failed embedding or model call, a database error, a missing or broken prompt file;
  MKC-367, decision 137), with a fixed detail: never the error's message, never "not
  covered".

Outside a run: no `run_log` rows; the retriever writes its log line (counts only).
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import SQLAlchemyError

from mkc.advisor.api import Db, get_decision_client, get_model_client
from mkc.api.auth import User, require_user
from mkc.api.embedder import get_query_embedder
from mkc.config import Settings, get_settings
from mkc.decision.client import DecisionClient
from mkc.models.client import ModelClient
from mkc.models.types import ModelError
from mkc.rag.answer import (
    MAX_QUESTION_CHARS,
    EmbedderUnavailableError,
    GroundedAnswer,
    PromptUnavailableError,
    UnknownRecordError,
    answer_why,
)
from mkc.rag.embeddings import QueryEmbedder

__all__ = ["WhyRequest", "get_query_embedder", "router"]

log = logging.getLogger("mkc.rag")

UNAVAILABLE = "The answer is unavailable"
NO_RECORD = "No approved record has this key"

router = APIRouter(prefix="/api/advisor", tags=["advisor"])


class WhyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_key: str = Field(min_length=1, max_length=200)
    question: str = Field(max_length=MAX_QUESTION_CHARS)

    @field_validator("question")
    @classmethod
    def _not_blank(cls, question: str) -> str:
        if not question.strip():
            raise ValueError("the question is empty")
        return question


@router.post("/why")
def why(
    body: WhyRequest,
    _user: Annotated[User, Depends(require_user)],
    session: Db,
    client: Annotated[ModelClient, Depends(get_model_client)],
    embedder: Annotated[QueryEmbedder | None, Depends(get_query_embedder)],
    decisions: Annotated[DecisionClient | None, Depends(get_decision_client)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> GroundedAnswer:
    try:
        return answer_why(
            session,
            body.record_key,
            body.question,
            client=client,
            embedder=embedder,
            decisions=decisions,
            min_cosine=settings.rag_min_cosine,
        )
    except UnknownRecordError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NO_RECORD) from None
    except (
        ModelError,
        EmbedderUnavailableError,
        PromptUnavailableError,  # MKC-367
        SQLAlchemyError,  # MKC-367
    ) as error:
        # The class name only: provider and database messages can carry the question.
        log.error("ask why unavailable: %s", type(error).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=UNAVAILABLE
        ) from None
