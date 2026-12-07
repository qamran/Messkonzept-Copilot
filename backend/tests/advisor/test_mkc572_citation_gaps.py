"""MKC-572.4: gap tests from the mutation pass on the citation check (`mkc.advisor.explain`).

Each test kills a mutant that survived the existing tests (named in its docstring).
"""

import pytest

from mkc.advisor.explain import CitationError, check_citations
from tests.advisor.test_explain import APPROVED, METERED, recommend


def test_a_citation_to_an_earlier_page_than_the_records_is_rejected() -> None:
    """C9 (`citation.page != record page` as `>`): a page before the record's own page is
    as wrong as one after it."""
    rec = recommend(METERED)
    cited = rec.citations[0]
    assert cited.page > 1
    earlier = rec.model_copy(
        update={"citations": [cited.model_copy(update={"page": cited.page - 1})]}
    )

    with pytest.raises(CitationError, match="is not the record's"):
        check_citations(earlier, APPROVED)
