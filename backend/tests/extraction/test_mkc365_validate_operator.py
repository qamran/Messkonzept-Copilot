"""MKC-365.2, decision 327: `validate_draft` stamps the item's operator, with the document hash,
before its schema check (decision 319's place), so the rules read the body as `save_draft`
would store it.

Pinned interface (lane E, 11.12.2026): the body `validate.schema_errors` gets from
`validate_draft` (the MKC-28 bench, concept 3's correct draft with `operator`
"Stromnetz Berlin") holds the document row's operator id; the result has no errors and no
warnings, as before.
"""

from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.extraction import operations
from tests.extraction.diagrams import BERLIN
from tests.extraction.test_validate_draft import PRINTED_PDF, db, validate  # noqa: F401
from tests.extraction.validation import errors, warnings


def test_validate_draft_checks_the_body_with_the_items_operator(
    db: sessionmaker[Session],  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[Any] = []
    real = operations.validate.schema_errors

    def spy(body: Any) -> Any:
        seen.append(body)
        return real(body)

    monkeypatch.setattr(operations.validate, "schema_errors", spy)
    _, result = validate(db, PRINTED_PDF, operator="Stromnetz Berlin")
    assert [b["operator"] for b in seen] == [BERLIN]
    assert errors(result) == [] and warnings(result) == [], result.data
