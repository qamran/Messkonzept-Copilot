"""The public read-only demo (MKC-43, feature 61; decisions 155 to 157).

Routes under `/api/public`, for visitors without sign-in. GET only, no path parameter, no
model, embedding or decision client, no database write:

- `GET /api/public/catalogue` and `GET /api/public/comparison`: the approved records, the
  same JSON as the signed-in `GET /api/catalogue` and `GET /api/catalogue/comparison`
  (`mkc.api.catalogue`'s own functions). The admin routes are not offered here.

Decision 156, the rate limit: `public_rate_limit_per_minute` requests per client and minute
over all public routes together, then 429. The counter lives in the router, so in one app.
The client is the TCP peer. Only when the peer is inside `trusted_proxies` is
`X-Forwarded-For` read, from the right: the first address that is not a trusted proxy. A
proxy appends the address it saw, so anything left of that is the visitor's own text.
"""

import ipaddress
import logging
import threading
import time
from collections.abc import Callable, Sequence

from fastapi import APIRouter, Depends, HTTPException, Request, status

from mkc.api import catalogue
from mkc.api.auth import User
from mkc.config import Settings

log = logging.getLogger("mkc.public")

PREFIX = "/api/public"
WINDOW_SECONDS = 60.0

Network = ipaddress.IPv4Network | ipaddress.IPv6Network
Clock = Callable[[], float]

_VISITOR = User(id="public-demo", role=None, is_admin=False)
"""Passed to the catalogue's route functions, which take the signed-in user and ignore it."""


def parse_networks(proxies: Sequence[str]) -> list[Network]:
    return [ipaddress.ip_network(proxy, strict=False) for proxy in proxies]


def _trusted(address: str, trusted: Sequence[Network]) -> bool:
    try:
        ip = ipaddress.ip_address(address.strip())
    except ValueError:
        return False
    return any(ip.version == network.version and ip in network for network in trusted)


def client_address(peer: str, forwarded: str | None, trusted: Sequence[Network]) -> str:
    """The address a request is counted under. The peer, unless it is a trusted proxy: then
    the rightmost `X-Forwarded-For` entry that is not a trusted proxy (the peer again when
    there is none)."""
    if not forwarded or not _trusted(peer, trusted):
        return peer
    for entry in reversed(forwarded.split(",")):
        candidate = entry.strip()
        if candidate and not _trusted(candidate, trusted):
            # Text a proxy saw as its peer; cut, so a junk entry can't grow the table.
            return candidate[:64]
    return peer


class RateLimiter:
    """A fixed window per client: `limit` requests, then none until the window is over."""

    def __init__(
        self, limit: int, window: float = WINDOW_SECONDS, clock: Clock = time.monotonic
    ) -> None:
        self._limit = limit
        self._window = window
        self._clock = clock
        self._lock = threading.Lock()
        self._windows: dict[str, tuple[float, int]] = {}

    def allow(self, client: str) -> bool:
        with self._lock:
            now = self._clock()
            start, count = self._windows.get(client, (now, 0))
            if now - start >= self._window:
                start, count = now, 0
                # A new window is a good moment to drop the clients whose window is over.
                self._windows = {
                    c: w for c, w in self._windows.items() if now - w[0] < self._window
                }
            if count >= self._limit:
                self._windows[client] = (start, count)
                return False
            self._windows[client] = (start, count + 1)
            return True

    def retry_after(self, client: str) -> int:
        with self._lock:
            start = self._windows.get(client, (self._clock(), 0))[0]
            return max(1, int(start + self._window - self._clock()) + 1)


def build_router(settings: Settings, clock: Clock = time.monotonic) -> APIRouter:
    """The public routes with their own rate limiter (one per app)."""
    limiter = RateLimiter(settings.public_rate_limit_per_minute, clock=clock)
    trusted = parse_networks(settings.trusted_proxies)

    def limit(request: Request) -> None:
        peer = request.client.host if request.client else "unknown"
        client = client_address(peer, request.headers.get("x-forwarded-for"), trusted)
        if not limiter.allow(client):
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests to the public demo; try again in a minute",
                headers={"Retry-After": str(limiter.retry_after(client))},
            )

    router = APIRouter(prefix=PREFIX, tags=["public"], dependencies=[Depends(limit)])

    @router.get("/catalogue")
    def public_catalogue() -> catalogue.Catalogue:
        return catalogue.catalogue(_VISITOR)

    @router.get("/comparison")
    def public_comparison() -> catalogue.Comparison:
        return catalogue.comparison(_VISITOR)

    return router
