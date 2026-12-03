"""MKC-43 (decision 156, development agent): the limiter and the client address, as units."""

import pytest
from pydantic import ValidationError

from mkc.api.public import RateLimiter, client_address, parse_networks
from mkc.config import Settings
from tests.public.stage import PUBLIC_CATALOGUE, app_client
from tests.public.test_public_rate_limit import PROXY, limited

__all__ = ["limited"]

TRUSTED = parse_networks(["10.42.0.0/16", "10.0.0.1", "fd00::/8"])
PEER = "10.42.0.7"


@pytest.mark.parametrize(
    ("peer", "forwarded", "client"),
    [
        ("203.0.113.5", "198.51.100.20", "203.0.113.5"),  # a direct visitor's header
        (PEER, None, PEER),
        (PEER, "", PEER),
        (PEER, "198.51.100.20", "198.51.100.20"),
        (PEER, "192.0.2.1, 198.51.100.20", "198.51.100.20"),  # the left part is free text
        (PEER, "198.51.100.20, 10.0.0.1, 10.42.3.3", "198.51.100.20"),
        (PEER, "10.42.0.1, 10.0.0.1", PEER),  # every entry is a proxy
        (PEER, " , ,", PEER),
        (PEER, "2001:db8::7", "2001:db8::7"),
        (PEER, "2001:db8::7, fd00::1", "2001:db8::7"),
        (PEER, "198.51.100.20, not-an-address", "not-an-address"),  # never skipped as trusted
        (PEER, "x" * 500, "x" * 64),
        ("testclient", "198.51.100.20", "testclient"),  # a peer that is no address
        ("fd00::9", "198.51.100.20", "198.51.100.20"),
    ],
)
def test_the_client_address(peer: str, forwarded: str | None, client: str) -> None:
    assert client_address(peer, forwarded, TRUSTED) == client


def test_no_trusted_proxy_means_the_header_is_never_read() -> None:
    assert client_address(PEER, "198.51.100.20", []) == PEER


def test_the_window_ends_after_a_minute() -> None:
    now = [50.0]
    limiter = RateLimiter(2, clock=lambda: now[0])

    assert [limiter.allow("a") for _ in range(3)] == [True, True, False]
    assert limiter.retry_after("a") == 61
    now[0] += 59.9
    assert limiter.allow("a") is False  # a refused request does not extend the window
    assert limiter.allow("b") is True
    now[0] += 0.1
    assert [limiter.allow("a") for _ in range(3)] == [True, True, False]


def test_clients_whose_window_is_over_are_forgotten() -> None:
    now = [0.0]
    limiter = RateLimiter(5, clock=lambda: now[0])
    for n in range(100):
        limiter.allow(f"client-{n}")
    now[0] += 30
    limiter.allow("late")
    now[0] += 30
    limiter.allow("client-0")  # its window is over: the table is pruned

    assert set(limiter._windows) == {"late", "client-0"}


def test_a_refusal_says_when_to_retry(limited: None) -> None:
    api = app_client()
    for _ in range(3):
        assert api.get(PUBLIC_CATALOGUE).status_code == 200

    refused = api.get(PUBLIC_CATALOGUE)

    assert refused.status_code == 429
    assert 1 <= int(refused.headers["Retry-After"]) <= 61


def test_all_trusted_entries_count_as_the_proxy(
    limited: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """k3s can hand Traefik a cluster address instead of the visitor's (source NAT): such
    requests share the proxy's bucket rather than getting no limit."""
    monkeypatch.setenv("MKC_TRUSTED_PROXIES", "10.42.0.0/16")
    api = app_client(PROXY)

    seen = [
        api.get(PUBLIC_CATALOGUE, headers={"X-Forwarded-For": f"10.42.0.{n}"}).status_code
        for n in range(1, 5)
    ]

    assert seen == [200, 200, 200, 429]


@pytest.mark.parametrize("value", ["10.42.0.0/33", "traefik", "10.42.0.0/16,,nope"])
def test_a_mistyped_proxy_range_stops_the_app(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("MKC_TRUSTED_PROXIES", value)

    with pytest.raises(ValidationError, match="MKC_TRUSTED_PROXIES"):
        Settings()


def test_a_host_address_inside_a_range_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MKC_TRUSTED_PROXIES", "10.42.0.7/16, 2001:db8::1")

    assert Settings().trusted_proxies == ["10.42.0.7/16", "2001:db8::1"]


@pytest.mark.parametrize("value", ["0", "-1"])
def test_the_limit_is_positive(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("MKC_PUBLIC_RATE_LIMIT_PER_MINUTE", value)

    with pytest.raises(ValidationError):
        Settings()
