"""MKC-667, decision 319 (issue #667; the Fable ruling 1, rule 3): `validate_draft` stamps the
item's document hash before its schema check, so a draft written to the new prompt (no
`source.document`: the harness sets it) gets no schema error for the missing field.

Pinned interface (the test agent, 10.12.2026; lane file `handoff/lane-v-next.md`):
`validate_draft` through the real registry with a `DocumentOps` (the MKC-28 bench), on
concept 3's correct draft whose `source` holds only `page`: no errors, no warnings, as the
same draft with the document hash has today. A placeholder value is not an error either.
"""

import pytest
from sqlalchemy.orm import Session, sessionmaker

from tests.extraction.diagrams import PV_PAGE
from tests.extraction.test_validate_draft import PRINTED_PDF, db, validate  # noqa: F401
from tests.extraction.validation import errors, warnings


@pytest.mark.parametrize(
    "source",
    [{"page": PV_PAGE}, {"document": "dummy", "page": PV_PAGE}],
    ids=["missing", "dummy"],
)
def test_a_draft_without_the_document_hash_has_no_schema_error(
    db: sessionmaker[Session],  # noqa: F811
    source: dict[str, object],
) -> None:
    _, result = validate(db, PRINTED_PDF, source=source)
    assert errors(result) == [] and warnings(result) == [], result.data
