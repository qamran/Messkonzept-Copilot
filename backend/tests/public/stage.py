"""MKC-43 (feature 61, decisions 155 to 157): helpers for the public read-only demo tests.

Pinned interface (the lane brief, coordinator rulings 1 and 2):

- Every public route lives under `PREFIX` (`/api/public`), in `mkc.api.public`, included by
  `create_app`. No sign-in. GET only. The three named routes:
  - `GET /api/public/catalogue`: the same JSON as the signed-in `GET /api/catalogue`;
  - `GET /api/public/comparison`: the same JSON as `GET /api/catalogue/comparison`;
  - `GET /api/public/examples`: `{"examples": [...]}`, the advisor examples computed from
    the default sites (decision 155), or a stored file's examples as they are.
- The per-client limit comes from `MKC_PUBLIC_RATE_LIMIT_PER_MINUTE`
  (`Settings.public_rate_limit_per_minute`), counted over every public route per client,
  per `create_app()` (one app's counter never leaks into another's). Over it: 429. The
  client is the peer address; only when the peer is in `MKC_TRUSTED_PROXIES`
  (`Settings.trusted_proxies`, comma-separated addresses or CIDR ranges) is
  `X-Forwarded-For` read, from the right: the first address that is not a trusted proxy.
- `mkc demo build [--sites FILE]` writes the examples to `MKC_DEMO_EXAMPLES_FILE`
  (`Settings.demo_examples_file`); while that file exists the route serves its `examples`
  as they are, otherwise it computes them.

The settings are given as environment variables (never as `Settings(...)` arguments), so
until they exist the tests fail on the missing route, not on an unknown argument.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine

from mkc.api.app import create_app
from mkc.config import Settings
from mkc.decision.client import DecisionClient
from mkc.models.client import EmbeddingClient, ModelClient
from mkc.rag.embeddings import ProviderEmbedder
from tests.advisor.test_rules_api import ISSUER, KEY, ORIGIN

PREFIX = "/api/public"
PUBLIC_CATALOGUE = f"{PREFIX}/catalogue"
PUBLIC_COMPARISON = f"{PREFIX}/comparison"
PUBLIC_EXAMPLES = f"{PREFIX}/examples"
NAMED = (PUBLIC_CATALOGUE, PUBLIC_COMPARISON, PUBLIC_EXAMPLES)

PEER = ("203.0.113.5", 50000)
"""A documentation address (RFC 5737) as the TCP peer of a direct visitor."""

WRITES = {"INSERT", "UPDATE", "DELETE", "TRUNCATE", "CREATE", "ALTER", "DROP", "MERGE", "COPY"}
CLIENTS = (ModelClient, EmbeddingClient, DecisionClient, ProviderEmbedder)


def make_app() -> FastAPI:
    """The app as configured by the environment (set the MKC_ settings first), with the Clerk
    test key."""
    settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
    return create_app(settings, key_resolver=lambda _t: KEY.public_key())


def app_client(client: tuple[str, int] = PEER, app: FastAPI | None = None) -> TestClient:
    """A test client of `app` (a new one by default), seen from the TCP peer `client`."""
    return TestClient(app or make_app(), client=client)


def _routes(routes: Any, prefix: str = "") -> Iterator[tuple[str, set[str]]]:
    """Every route with its full path. FastAPI 0.165 keeps an included router as one entry of
    `app.routes` (no `path` of its own), so its routes are read from the router itself."""
    for route in routes:
        included = getattr(route, "original_router", None)
        if included is not None:
            yield from _routes(included.routes, prefix + route.include_context.prefix)
        elif getattr(route, "path", ""):
            yield prefix + route.path, set(getattr(route, "methods", None) or set())


def public_paths(api: TestClient) -> dict[str, set[str]]:
    """Every route under the prefix, with its methods (read from the app, so a route added
    later is covered too)."""
    found: dict[str, set[str]] = {}
    for path, methods in _routes(api.app.routes):  # type: ignore[attr-defined]
        if path == PREFIX or path.startswith(PREFIX + "/"):
            found.setdefault(path, set()).update(methods)
    return found


def spy_on_model_clients(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record (and refuse) every construction of a model, embedding or decision client."""
    calls: list[str] = []

    def refusing(name: str) -> Any:
        def refuse(*_args: Any, **_kwargs: Any) -> Any:
            calls.append(name)
            raise RuntimeError(f"a public route or the demo build built a {name}")

        return refuse

    for cls in CLIENTS:
        monkeypatch.setattr(cls, "__init__", refusing(cls.__name__))
        monkeypatch.setattr(cls, "from_settings", refusing(f"{cls.__name__}.from_settings"))
    return calls


@contextmanager
def db_writes() -> Iterator[list[str]]:
    """Every writing SQL statement sent by any engine while the block runs."""
    seen: list[str] = []

    def before(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        words = statement.lstrip().split(None, 1)
        if words and words[0].upper() in WRITES:
            seen.append(statement)

    event.listen(Engine, "before_cursor_execute", before)
    try:
        yield seen
    finally:
        event.remove(Engine, "before_cursor_execute", before)
