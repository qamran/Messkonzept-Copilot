"""MKC-43 (feature 61, coordinator ruling 1): the public routes are rate-limited per client.

Pinned (see `stage.py`): the limit is `MKC_PUBLIC_RATE_LIMIT_PER_MINUTE` requests per client
over all public routes together; the next one gets 429. The counter belongs to one
`create_app()`. The limit covers only the public prefix: the probes (`/health`) and the
signed-in routes keep answering.

The client address, behind the Traefik proxy: uvicorn runs without `--forwarded-allow-ips`
(backend/Dockerfile), so the TCP peer is the proxy. `X-Forwarded-For` is read only when the
peer is in `MKC_TRUSTED_PROXIES`, and then from the right (the proxy appends the address it
saw; anything left of it is the visitor's own text). A visitor who changes the left part of
the header, or sends one directly, stays in the same bucket.
"""

import itertools
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from tests.advisor.test_rules_api import user
from tests.catalogue.shelf import CATALOGUE
from tests.public.stage import (
    NAMED,
    PEER,
    PUBLIC_CATALOGUE,
    PUBLIC_COMPARISON,
    PUBLIC_EXAMPLES,
    app_client,
    make_app,
)

PROXY = ("10.42.0.7", 41000)
"""A pod address of the k3s pod range: the Traefik proxy as the TCP peer."""
VISITOR = "198.51.100.20"
OTHER_VISITOR = "198.51.100.21"


@pytest.fixture
def limited(engine: Engine, monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> None:
    monkeypatch.setenv("MKC_PUBLIC_RATE_LIMIT_PER_MINUTE", "3")
    monkeypatch.setenv("MKC_DEMO_EXAMPLES_FILE", f"{tmp_path}/demo_examples.json")


def spoofed() -> Iterator[str]:
    """A different made-up left part of `X-Forwarded-For` on every request."""
    for n in itertools.count(1):
        yield f"192.0.2.{n % 250 + 1}"


def statuses(api: TestClient, count: int, path: str = PUBLIC_CATALOGUE, **kw: object) -> list[int]:
    return [api.get(path, **kw).status_code for _ in range(count)]  # type: ignore[arg-type]


@pytest.mark.parametrize("limit", [2, 4])
def test_public_routes_rate_limited(
    engine: Engine, monkeypatch: pytest.MonkeyPatch, tmp_path: object, limit: int
) -> None:
    monkeypatch.setenv("MKC_PUBLIC_RATE_LIMIT_PER_MINUTE", str(limit))
    monkeypatch.setenv("MKC_DEMO_EXAMPLES_FILE", f"{tmp_path}/demo_examples.json")
    api = app_client()

    # The limit counts every public route of one client together.
    paths = itertools.cycle(NAMED)
    seen = [api.get(next(paths)).status_code for _ in range(limit + 2)]

    assert seen == [200] * limit + [429, 429]


def test_the_limit_is_per_client(limited: None) -> None:
    app = make_app()
    first = app_client(PEER, app)
    second = app_client(("203.0.113.6", 50001), app)

    assert statuses(first, 4) == [200, 200, 200, 429]
    assert statuses(second, 1) == [200]


def test_the_counter_belongs_to_one_app(limited: None) -> None:
    assert statuses(app_client(), 4) == [200, 200, 200, 429]
    assert statuses(app_client(), 1) == [200]


def test_the_limit_leaves_the_probes_and_the_signed_in_routes_alone(limited: None) -> None:
    api = app_client()
    assert statuses(api, 4)[-1] == 429

    assert api.get("/health").status_code == 200
    assert api.get("/api/version").status_code == 200
    assert api.get(CATALOGUE, headers=user()).status_code == 200


def test_a_direct_visitor_cannot_escape_with_a_forwarded_header(
    limited: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MKC_TRUSTED_PROXIES", "10.42.0.0/16")
    api = app_client(PEER)  # not a trusted proxy: its X-Forwarded-For is ignored
    fake = spoofed()

    seen = [
        api.get(PUBLIC_COMPARISON, headers={"X-Forwarded-For": next(fake)}).status_code
        for _ in range(4)
    ]

    assert seen == [200, 200, 200, 429]


def test_behind_the_proxy_the_left_part_of_the_header_does_not_count(
    limited: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MKC_TRUSTED_PROXIES", "10.42.0.0/16")
    api = app_client(PROXY)
    fake = spoofed()

    seen = [
        api.get(
            PUBLIC_EXAMPLES, headers={"X-Forwarded-For": f"{next(fake)}, {VISITOR}"}
        ).status_code
        for _ in range(4)
    ]

    assert seen == [200, 200, 200, 429]


def test_behind_the_proxy_two_visitors_have_two_buckets(
    limited: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MKC_TRUSTED_PROXIES", "10.42.0.0/16")
    api = app_client(PROXY)

    first = statuses(api, 4, headers={"X-Forwarded-For": VISITOR})
    second = statuses(api, 1, headers={"X-Forwarded-For": OTHER_VISITOR})

    assert (first, second) == ([200, 200, 200, 429], [200])


def test_a_trusted_hop_inside_the_header_is_skipped(
    limited: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two proxies (a load balancer, then Traefik): the visitor is the rightmost address that
    is not a trusted proxy, so it shares a bucket with the same visitor seen through one hop."""
    monkeypatch.setenv("MKC_TRUSTED_PROXIES", "10.42.0.0/16,10.0.0.1")
    api = app_client(PROXY)

    one_hop = statuses(api, 2, headers={"X-Forwarded-For": VISITOR})
    two_hops = statuses(api, 2, headers={"X-Forwarded-For": f"{VISITOR}, 10.0.0.1"})

    assert one_hop + two_hops == [200, 200, 200, 429]


def test_without_trusted_proxies_the_proxy_is_one_client(
    limited: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The safe default: no trusted proxy configured, the header is never read."""
    monkeypatch.delenv("MKC_TRUSTED_PROXIES", raising=False)
    api = app_client(PROXY)

    first = statuses(api, 3, headers={"X-Forwarded-For": VISITOR})
    second = statuses(api, 1, headers={"X-Forwarded-For": OTHER_VISITOR})

    assert (first, second) == ([200, 200, 200], [429])


def test_the_settings_read_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.config import Settings

    monkeypatch.setenv("MKC_PUBLIC_RATE_LIMIT_PER_MINUTE", "7")
    monkeypatch.setenv("MKC_TRUSTED_PROXIES", "10.42.0.0/16, 10.0.0.1")
    settings = Settings()

    assert getattr(settings, "public_rate_limit_per_minute", None) == 7
    assert getattr(settings, "trusted_proxies", None) == ["10.42.0.0/16", "10.0.0.1"]
    monkeypatch.delenv("MKC_PUBLIC_RATE_LIMIT_PER_MINUTE")
    monkeypatch.delenv("MKC_TRUSTED_PROXIES")
    defaults = Settings()
    assert getattr(defaults, "public_rate_limit_per_minute", 0) > 0
    assert getattr(defaults, "trusted_proxies", None) == []
