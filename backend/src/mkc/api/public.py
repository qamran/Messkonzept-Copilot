"""The public read-only demo (MKC-43, feature 61; decisions 155 to 157).

Routes under `/api/public`, for visitors without sign-in. GET only, no path parameter, no
model, embedding or decision client, no database write:

- `GET /api/public/catalogue` and `GET /api/public/comparison`: the approved records, the
  same JSON as the signed-in `GET /api/catalogue` and `GET /api/catalogue/comparison`
  (`mkc.api.catalogue`'s own functions). The admin routes are not offered here.
- `GET /api/public/examples`: `{"examples": [{id, title, facts, recommendation}]}`. Each
  `recommendation` is `recommend_site` (the deterministic match over the stored rule table
  and the approved catalogue, checked by `check_citations`) for one site of the fixed list
  `DEFAULT_SITES`, with `legal_reasons` null. Decision 155: the examples are computed from
  the live catalogue and kept per app for `demo_examples_cache_seconds`; nothing is stored
  in the pod. When `demo_examples_file` is set and the file exists, the route serves that
  file's examples as stored (`mkc demo build` writes such a file as a preview).

Decision 156, the rate limit: `public_rate_limit_per_minute` requests per client and minute
over all public routes together, then 429. The counter lives in the router, so in one app
(and in one API replica). Every new window drops the windows that are over (decision 182).
The client is the TCP peer. Only when the peer is inside `trusted_proxies` is
`X-Forwarded-For` read, from the right: the first address that is not a trusted proxy. A
proxy appends the address it saw, so anything left of that is the visitor's own text.
"""

import ipaddress
import json
import logging
import os
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from mkc.advisor.explain import CitationError, recommend_site
from mkc.advisor.facts import SiteFacts
from mkc.api import catalogue
from mkc.api.auth import User
from mkc.config import Settings
from mkc.db.session import get_engine

log = logging.getLogger("mkc.public")

PREFIX = "/api/public"
WINDOW_SECONDS = 60.0

Network = ipaddress.IPv4Network | ipaddress.IPv6Network
Clock = Callable[[], float]

_VISITOR = User(id="public-demo", role=None, is_admin=False)
"""Passed to the catalogue's route functions, which take the signed-in user and ignore it."""


class DemoSite(BaseModel):
    """One example site: synthetic facts, as the advisor's form would send them."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    facts: SiteFacts


def _site(id: str, title: str, **facts: Any) -> DemoSite:
    return DemoSite(id=id, title=title, facts=SiteFacts(operator_id="stromnetz-berlin", **facts))


_PV = {"kwp": 9.5, "feed_in": "surplus", "generation_metered": False}

DEFAULT_SITES: tuple[DemoSite, ...] = (
    _site("berlin-pv-surplus", "Synthetic house in Berlin: PV with surplus feed-in", pv=_PV),
    _site(
        "berlin-pv-battery",
        "Synthetic house in Berlin: PV and a battery on the PV inverter",
        pv=_PV,
        battery={"present": True, "inverter": "shared"},
    ),
    _site(
        "berlin-pv-full-feed-in",
        "Synthetic house in Berlin: PV that feeds in all of its generation",
        pv=_PV | {"feed_in": "full"},
    ),
    _site(
        "berlin-heat-pump",
        "Synthetic house in Berlin: a heat pump under Paragraph 14a, Modul 2",
        sve=[{"type": "heat_pump", "modul14a": 2}],
    ),
    _site(
        "berlin-pv-meter-open",
        "Synthetic house in Berlin: PV, generation meter not yet known",
        pv=_PV | {"generation_metered": None},
        unknown=["pv.generation_metered"],
    ),
    _site(
        "berlin-heat-pump-modul1",
        "Synthetic house in Berlin: a heat pump under Paragraph 14a, Modul 1",
        sve=[{"type": "heat_pump", "modul14a": 1}],
    ),
)
"""The demo's fixed sites (decision 157): all synthetic, all of an operator with approved
records in production (Stromnetz Berlin). A constant, so the image needs no data file. The
last one (decision 184, MKC-438) is a site no rule fits: the Berlin rules name a heat pump
only under Modul 2, so the demo also shows a `none` result."""

_SITES = TypeAdapter(list[DemoSite])


def load_sites(path: Path) -> list[DemoSite]:
    """The sites of a YAML list of `{id, title, facts}`; `ValueError` for a file that can't
    be read, is not such a list, is empty or repeats an id."""
    try:
        sites = _SITES.validate_python(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, yaml.YAMLError, ValidationError) as error:
        raise ValueError(f"sites file {path}: {error}") from error
    ids = [site.id for site in sites]
    if not sites or len(set(ids)) != len(ids):
        raise ValueError(f"sites file {path}: needs at least one site and unique ids")
    return sites


def build_example(session: Session, site: DemoSite) -> dict[str, Any]:
    """One example as JSON: the site and its deterministic recommendation. No model client
    is passed, so none is used; a `CitationError` propagates."""
    recommendation = recommend_site(session, site.facts)
    return site.model_dump(mode="json") | {"recommendation": recommendation.model_dump(mode="json")}


def build_examples(session: Session, sites: Sequence[DemoSite]) -> list[dict[str, Any]]:
    return [build_example(session, site) for site in sites]


def write_examples(path: Path, examples: list[dict[str, Any]]) -> None:
    """Write `{"examples": [...]}`; the file is replaced in one step, never half-written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    partial.write_text(
        json.dumps({"examples": examples}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    os.replace(partial, path)


def stored_examples(file: str) -> list[Any] | None:
    """The examples of a stored file, as they are; None when no file is set, it does not
    exist or it is not `{"examples": [...]}` (the route then computes them)."""
    if not file or not Path(file).is_file():
        return None
    try:
        examples = json.loads(Path(file).read_text(encoding="utf-8"))["examples"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        log.warning("demo examples file unreadable (%s); computing", type(error).__name__)
        return None
    if not isinstance(examples, list):
        log.warning("demo examples file holds no list of examples; computing")
        return None
    return examples


def computed_examples() -> list[dict[str, Any]]:
    """The default sites against the live catalogue and rule table. Read-only. A site whose
    recommendation fails its citation check is left out, never shown without a citation."""
    examples = []
    with Session(get_engine()) as session:
        for site in DEFAULT_SITES:
            try:
                examples.append(build_example(session, site))
            except CitationError:
                log.warning("demo example %s failed its citation check; left out", site.id)
    return examples


class ExamplesCache:
    """The computed examples of one app, recomputed after `seconds`. A failed computation
    is not kept: the error propagates and the next request tries again."""

    def __init__(self, seconds: float, clock: Clock = time.monotonic) -> None:
        self._seconds = seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._kept: tuple[float, list[dict[str, Any]]] | None = None

    def get(self, compute: Callable[[], list[dict[str, Any]]]) -> list[dict[str, Any]]:
        # Decision 183: `compute` runs outside the lock, with no single-flight, so a slow
        # database never makes another request wait on the lock. Two cold callers may both
        # compute; the last one to finish keeps its value. The lock guards only the kept pair.
        with self._lock:
            now = self._clock()
            if self._kept is not None and now < self._kept[0]:
                return self._kept[1]
        examples = compute()
        with self._lock:
            self._kept = (now + self._seconds, examples)
        return examples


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
        self._swept: float | None = None  # the time of the last cleanup

    def _sweep(self, now: float) -> None:
        """Drop every window that is over at `now`. Called under the lock."""
        self._windows = {c: w for c, w in self._windows.items() if now - w[0] < self._window}

    def allow(self, client: str) -> bool:
        with self._lock:
            now = self._clock()
            start, count = self._windows.get(client, (now, 0))
            if client not in self._windows or now - start >= self._window:
                start, count = now, 0
                # Decisions 182 and 197: a new window (a first-time client included) cleans
                # the table, but at most once per window, so a flood of one-off addresses
                # never rebuilds it per request; the table holds at most two windows' clients.
                if self._swept is None or now - self._swept >= self._window:
                    self._sweep(now)
                    self._swept = now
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
    """The public routes with their own rate limiter and examples cache (one per app)."""
    limiter = RateLimiter(settings.public_rate_limit_per_minute, clock=clock)
    cache = ExamplesCache(settings.demo_examples_cache_seconds, clock=clock)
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

    @router.get("/examples")
    def public_examples() -> dict[str, list[Any]]:
        stored = stored_examples(settings.demo_examples_file)
        if stored is not None:
            return {"examples": stored}
        return {"examples": cache.get(computed_examples)}

    return router
