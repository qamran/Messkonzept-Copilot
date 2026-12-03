"""MKC-43 (test agent, mutation pass): tests for the mutants the first tests let live."""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session

from mkc.advisor.explain import recommend_site
from mkc.api import public
from mkc.api.public import ExamplesCache, RateLimiter
from mkc.config import Settings
from tests.public.stage import PUBLIC_CATALOGUE, PUBLIC_EXAMPLES, app_client
from tests.public.test_demo_computed import DEMO_SITES, IDS, scenario_sites
from tests.public.test_demo_examples import out
from tests.public.test_public_rate_limit import OTHER_VISITOR, PROXY, VISITOR, limited

__all__ = ["limited", "out", "scenario_sites"]


def test_retry_after_counts_down_to_the_end_of_the_window() -> None:
    now = [100.0]
    limiter = RateLimiter(1, clock=lambda: now[0])
    assert [limiter.allow("a"), limiter.allow("a")] == [True, False]

    now[0] += 30

    assert limiter.retry_after("a") == 31  # the window began at 100, not at the refusal


def test_a_trailing_comma_in_the_proxy_list_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MKC_TRUSTED_PROXIES", "10.42.0.0/16, ,10.0.0.1,")

    assert Settings().trusted_proxies == ["10.42.0.0/16", "10.0.0.1"]


def test_a_host_address_inside_a_range_is_trusted_as_its_range(
    limited: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The settings accept `10.42.0.7/16`, so the router must too: the app starts and trusts
    the whole range."""
    monkeypatch.setenv("MKC_TRUSTED_PROXIES", "10.42.0.7/16")
    api = app_client(PROXY)

    first = [
        api.get(PUBLIC_CATALOGUE, headers={"X-Forwarded-For": VISITOR}).status_code
        for _ in range(4)
    ]
    second = api.get(PUBLIC_CATALOGUE, headers={"X-Forwarded-For": OTHER_VISITOR}).status_code

    assert (first, second) == ([200, 200, 200, 429], 200)


def test_a_stored_file_with_no_examples_is_served_as_stored(scenario_sites: Path) -> None:
    scenario_sites.write_text(json.dumps({"examples": []}), encoding="utf-8")

    assert app_client().get(PUBLIC_EXAMPLES).json() == {"examples": []}


def test_only_a_citation_failure_leaves_a_site_out(
    scenario_sites: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Any other error (the database, a bug) propagates, so the cache never keeps a list
    with sites silently missing."""
    down = [True]

    def failing(session: Session, facts: Any) -> Any:
        if down[0] and facts == DEMO_SITES[1].facts:
            raise RuntimeError("synthetic: database down")
        return recommend_site(session, facts)

    monkeypatch.setattr(public, "recommend_site", failing)
    cache = ExamplesCache(300, clock=lambda: 0.0)

    with pytest.raises(RuntimeError, match="database down"):
        cache.get(public.computed_examples)
    down[0] = False
    assert [example["id"] for example in cache.get(public.computed_examples)] == IDS
