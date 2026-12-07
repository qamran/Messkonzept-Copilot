"""MKC-572.5: coverage gap test for `mkc.extraction.validate.read_region`.

A task without a page number has no region: empty lines and no stated code, and the page
reader is never asked (no page to read, so no code can be claimed as stated).
"""

from typing import Any

import pytest

from tests.extraction.conftest import make_pdf


@pytest.mark.parametrize("page", [None, "1", 1.0], ids=["no-page", "page-as-text", "page-float"])
def test_a_task_without_a_page_has_an_empty_region(page: Any) -> None:
    from mkc.extraction.validate import Region, read_region

    def reader(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("no page to read")

    task: dict[str, Any] = {"bbox": [0, 0, 100, 100]}
    if page is not None:
        task["page"] = page

    assert read_region(make_pdf([["LBS 9992000000042"]]), task, reader) == Region((), ())
