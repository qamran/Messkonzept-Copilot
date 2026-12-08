"""The "Models and prompts" page's stored versions (MKC-595.14, issue #609, decision 287).

The files stay the defaults: `models.yaml` for a role's model, the prompt files and constants
(`mkc.models.prompt_catalog`) for a prompt. The table `model_setting` holds the changes an
admin made on the page as append-only versions; the newest version of a role or prompt wins,
and a reset (a version with no value) points back to the file. `SettingsStore` reads the table
at every resolution, so a change reaches the next call of a client that is already built.

Reading degrades: when the table cannot be read (no migration `0022` yet, the database
unreachable) the store logs it once and every role and prompt resolves to its file default
for the next `RETRY_SECONDS`. Writing never degrades: it raises.
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from mkc.db.models import ModelSetting
from mkc.models.config import ModelsConfig, Price
from mkc.models.prompt_catalog import ResolvedPrompt, default_prompt
from mkc.models.types import Provider, Role

log = logging.getLogger(__name__)

Kind = Literal["role", "prompt"]

RETRY_SECONDS = 60.0
"""After a failed read the store answers "no override" this long before it reads again."""


@dataclass(frozen=True)
class StoredVersion:
    """One row of `model_setting`."""

    id: int
    kind: Kind
    key: str
    value: dict[str, Any] | None
    reset: bool
    reason: str
    by: str
    at: datetime

    @property
    def version(self) -> str:
        """`<key>.db<id>`; a reset's own id names the row, the entry shows the default."""
        return f"{self.key}.db{self.id}"


def _version(row: ModelSetting) -> StoredVersion:
    kind: Kind = "role" if row.kind == "role" else "prompt"
    return StoredVersion(
        id=row.id,
        kind=kind,
        key=row.key,
        value=row.value,
        reset=row.reset,
        reason=row.reason,
        by=row.created_by,
        at=row.created_at,
    )


class SettingsStore:
    """The table `model_setting` through `sessions` (a `sessionmaker`, or any callable that
    returns a `Session`). Nothing is cached: each read is one query."""

    def __init__(self, sessions: Callable[[], Session]) -> None:
        self._sessions = sessions
        self._quiet_until = 0.0

    # --- reads (degrade to "no override") ------------------------------------------------

    def latest(self, kind: Kind, key: str) -> StoredVersion | None:
        """The newest version of one role or prompt, or None (file default)."""
        found = self._read(lambda s: _newest(s, kind, key))
        return found[0] if found else None

    def latest_all(self, kind: Kind) -> dict[str, StoredVersion]:
        """The newest version of every role or prompt that has one."""
        newest: dict[str, StoredVersion] = {}
        for version in self._read(lambda s: _every(s, kind, None)):
            newest.setdefault(version.key, version)
        return newest

    def history(self, kind: Kind, key: str) -> list[StoredVersion]:
        """Every version of one role or prompt, newest first."""
        return self._read(lambda s: _every(s, kind, key))

    def _read(self, query: Callable[[Session], list[StoredVersion]]) -> list[StoredVersion]:
        if time.monotonic() < self._quiet_until:
            return []
        try:
            with self._sessions() as session:
                return query(session)
        except SQLAlchemyError as error:
            self._quiet_until = time.monotonic() + RETRY_SECONDS
            log.warning(
                "model settings unreadable (%s); file defaults for %.0f s",
                type(error).__name__,
                RETRY_SECONDS,
            )
            return []

    # --- writes (raise) ----------------------------------------------------------------

    def append(
        self, kind: Kind, key: str, *, value: dict[str, Any] | None, reason: str, by: str
    ) -> StoredVersion:
        """Add one version; `value` None is a reset. Returns the stored row."""
        with self._sessions() as session:
            row = ModelSetting(
                kind=kind,
                key=key,
                value=value,
                reset=value is None,
                reason=reason,
                created_by=by,
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            self._quiet_until = 0.0
            return _version(row)


def _newest(session: Session, kind: Kind, key: str) -> list[StoredVersion]:
    row = session.scalars(
        select(ModelSetting)
        .where(ModelSetting.kind == kind, ModelSetting.key == key)
        .order_by(ModelSetting.id.desc())
        .limit(1)
    ).first()
    return [] if row is None else [_version(row)]


def _every(session: Session, kind: Kind, key: str | None) -> list[StoredVersion]:
    query = select(ModelSetting).where(ModelSetting.kind == kind)
    if key is not None:
        query = query.where(ModelSetting.key == key)
    rows = session.scalars(query.order_by(ModelSetting.id.desc())).all()
    return [_version(r) for r in rows]


# --- a role's model ----------------------------------------------------------------------


@dataclass(frozen=True)
class ResolvedRole:
    """What a role's next call uses: the file default or the newest stored version."""

    role: Role
    provider: Provider
    model: str
    price: Price | None
    version: str
    """`<role>.default` or `<role>.db<id>`."""
    last: StoredVersion | None
    """The newest stored version (a reset too), or None."""

    @property
    def model_id(self) -> str:
        return f"{self.provider}:{self.model}"


def resolve_role(config: ModelsConfig, role: Role, last: StoredVersion | None) -> ResolvedRole:
    """The role's model: `last` when it is a change, else `models.yaml`'s. The price is the
    one entered with the change, else the file's (None when neither has one)."""
    if last is None or last.reset or last.value is None:
        target = config.roles[role]
        price = config.prices.get(target.provider, {}).get(target.model)
        return ResolvedRole(role, target.provider, target.model, price, f"{role}.default", last)
    provider: Provider = last.value["provider"]
    model = str(last.value["model"])
    entered = last.value.get("price")
    price = (
        Price.model_validate(entered)
        if entered is not None
        else config.prices.get(provider, {}).get(model)
    )
    return ResolvedRole(role, provider, model, price, last.version, last)


def resolve_prompt(prompt_id: str, last: StoredVersion | None) -> ResolvedPrompt:
    """A prompt as the next call sends it: the file default with `last`'s text in the named
    editable part, when `last` is a change. An unknown id is a `KeyError`."""
    default = default_prompt(prompt_id)
    if last is None or last.reset or last.value is None:
        return default
    name = str(last.value.get("part") or default.editable.name)
    return default.with_text(name, str(last.value["text"]), last.version)


def effective_config(config: ModelsConfig, roles: dict[Role, ResolvedRole]) -> ModelsConfig:
    """`config` with the resolved roles and their prices: what a check made before a call
    (decision 108's family check, E6's cost projection) must read."""
    mapped = {r: {"provider": x.provider, "model": x.model} for r, x in roles.items()}
    prices: dict[str, dict[str, Any]] = {
        p: {m: price.model_dump() for m, price in models.items()}
        for p, models in config.prices.items()
    }
    for resolved in roles.values():
        if resolved.price is not None:
            prices.setdefault(resolved.provider, {})[resolved.model] = resolved.price.model_dump()
    data = config.model_dump()
    data["roles"] = {**data["roles"], **mapped}
    data["prices"] = prices
    return ModelsConfig.model_validate(data)
