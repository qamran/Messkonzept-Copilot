"""The "Models and prompts" page's API (MKC-595.14, issue #609, decision 287); admin only.

- `GET /api/admin/models`: every role with its model, provider, price, version and prompts;
  every prompt in parts (fixed and editable) with its full text; the eval judges; the E6
  candidates (read-only, from their file); `models.yaml`'s price table; the spend so far
  against the budget.
- `PUT /api/admin/models/roles/{role}` and `PUT /api/admin/models/prompts/{prompt_id}`: a new
  version, with a reason. `POST .../reset`: a version that points back to the file.
  `GET .../history`: every stored version, newest first.

Every change is checked here, on the server, before anything is stored; a refused change is
a 422 whose `detail` names the reason, and it stores nothing (`checks`).
"""

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from mkc.api.auth import User, require_admin
from mkc.config import Settings, get_settings
from mkc.db.models import RunLog
from mkc.eval.paths import eval_path
from mkc.models.config import DEFAULT_MODELS_FILE, ModelsConfig, Price, load_models_config
from mkc.models.prompt_catalog import BY_ID, CATALOG, ResolvedPrompt, prompt_ids
from mkc.models.settings import (
    ResolvedRole,
    SettingsStore,
    StoredVersion,
    effective_config,
    resolve_prompt,
    resolve_role,
)
from mkc.models.types import ROLES, Provider, Role

log = logging.getLogger(__name__)

BASE = "/api/admin/models"

JUDGED: dict[Role, tuple[Role, ...]] = {
    "gold_draft": ("extract_vision",),  # decision 88: independent gold
    "rule_check": ("rule_draft",),  # decision 108
    "e7_judge": ("explain",),  # decision 154
    "e3_judge": (),  # decision 148: the explanation is a template (decision 111)
    "e6_judge": ("extract_vision", "infer_lbs"),  # MKC-620: it grades their candidates
    "judge": (),
}
"""Each judge role and the roles whose text it judges; a judge never shares a model family
with them (design section 10). `e3_judge` and `judge` judge no model role's text."""

RUN_LOG_SUITES = frozenset({"e1", "e1-berlin-test", "e4", "e9"})
"""Suites whose spend comes from `run_log` (their harness runs): already in `runs_eur`."""

REPORTS_DIR = eval_path("reports")  # MKC-626: MKC_EVAL_DIR, in the image too
CANDIDATES_FILE = eval_path("e6", "candidates.yaml")
NOT_RECORDED = "eval spend not recorded"


# --- bodies ---------------------------------------------------------------------------------


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1)

    @field_validator("reason")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("a reason is required")
        return value.strip()


class RoleChange(_Body):
    provider: Provider
    model: str = Field(min_length=1)
    price: Price | None = None


class PromptChange(_Body):
    text: str = Field(min_length=1)
    part: str | None = None


class Reset(_Body):
    pass


# --- the checks -------------------------------------------------------------------------------


class Refused(Exception):
    """A change the checks refuse; the message is the 422's `detail`."""


def family(provider: str, model: str) -> str:
    from mkc.gold.draft import model_family

    return model_family(provider, model)  # type: ignore[arg-type]


def check_role(config: ModelsConfig, roles: dict[Role, ResolvedRole]) -> None:
    """Refuse a role map whose model has no price, is a `-contributor` model, is no OpenRouter
    id, or puts a judge into the family of a role it judges (either way round)."""
    for resolved in roles.values():
        if "-contributor" in resolved.model.lower():
            raise Refused(
                f"{resolved.model_id} is a -contributor model: that tier may train on prompts "
                "and completions; never used"
            )
        if resolved.provider == "openrouter" and "/" not in resolved.model:
            raise Refused(f"{resolved.model_id}: an OpenRouter model id is <vendor>/<model>")
        if resolved.price is None:
            raise Refused(
                f"no price for {resolved.model_id}: enter its input and output price (USD per "
                "million tokens, from OpenRouter's zero-data-retention list)"
            )
    for judge, judged in JUDGED.items():
        for other in judged:
            a, b = roles[judge], roles[other]
            if family(a.provider, a.model) == family(b.provider, b.model):
                raise Refused(
                    f"{judge} judges {other}: {a.model_id} and {b.model_id} are the same "
                    f"model family ({family(a.provider, a.model)}); a judge never shares a "
                    "family with the role it judges (design section 10)"
                )


# --- the store and the view -------------------------------------------------------------------


def get_sessions() -> sessionmaker[Session]:
    """FastAPI dependency: sessions on the app's database (tests set DATABASE_URL)."""
    from mkc.db.session import get_engine

    return sessionmaker(get_engine())


def get_store(sessions: Annotated[sessionmaker[Session], Depends(get_sessions)]) -> SettingsStore:
    return SettingsStore(sessions)


def get_models_config(settings: Annotated[Settings, Depends(get_settings)]) -> ModelsConfig:
    path = Path(settings.models_file) if settings.models_file else DEFAULT_MODELS_FILE
    return load_models_config(path)


def _change(last: StoredVersion | None) -> dict[str, Any] | None:
    if last is None:
        return None
    return {"by": last.by, "at": last.at.isoformat(), "reason": last.reason}


def _price(price: Price | None) -> dict[str, Any] | None:
    return None if price is None else price.model_dump()


def role_entry(resolved: ResolvedRole) -> dict[str, Any]:
    return {
        "role": resolved.role,
        "provider": resolved.provider,
        "model": resolved.model,
        "version": resolved.version,
        "price": _price(resolved.price),
        "prompt_ids": prompt_ids(resolved.role),
        "last_change": _change(resolved.last),
    }


def prompt_entry(prompt: ResolvedPrompt, last: StoredVersion | None) -> dict[str, Any]:
    return {
        "id": prompt.prompt_id,
        "version": prompt.version,
        "source": prompt.source,
        "parts": [{"name": p.name, "text": p.text, "editable": p.editable} for p in prompt.parts],
        "full_text": prompt.text,
        "last_change": _change(last),
    }


def _roles(config: ModelsConfig, store: SettingsStore) -> dict[Role, ResolvedRole]:
    stored = store.latest_all("role")
    return {r: resolve_role(config, r, stored.get(r)) for r in ROLES}


def _e6_candidates(config: ModelsConfig) -> list[dict[str, Any]]:
    from mkc.eval.e6 import load_candidates

    try:
        candidates = load_candidates(CANDIDATES_FILE)
    except (OSError, ValueError) as error:
        log.warning("E6 candidates not shown: %s", type(error).__name__)
        return []
    shown = []
    for role, entries in candidates.roles.items():
        for c in entries:
            price = c.price or config.prices.get(c.provider, {}).get(c.model)
            shown.append(
                {"role": role, "provider": c.provider, "model": c.model, "price": _price(price)}
            )
    return shown


def _runs_eur(sessions: Callable[[], Session]) -> Decimal:
    """The billed model calls of every run (`live` and `record`; never `replay`, decision 172)."""
    try:
        with sessions() as session:
            total = session.scalar(
                select(func.coalesce(func.sum(RunLog.cost_eur), 0)).where(
                    RunLog.mode.in_(("live", "record"))
                )
            )
    except SQLAlchemyError as error:
        log.warning("run spend unreadable: %s", type(error).__name__)
        return Decimal(0)
    return Decimal(str(total or 0))


def _evals_eur(folder: Path) -> tuple[Decimal, bool]:
    """The recorded spend of the stored eval reports that are not replays and whose spend is
    not already in `run_log`; and whether any report recorded one."""
    total, recorded = Decimal(0), False
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(report, dict) or report.get("mode") == "replay":
            continue
        if report.get("suite") in RUN_LOG_SUITES or report.get("spend_eur") is None:
            continue
        try:
            total += Decimal(str(report["spend_eur"]))
        except ArithmeticError:
            continue
        recorded = True
    return total, recorded


def spend(settings: Settings, sessions: Callable[[], Session]) -> dict[str, Any]:
    runs = _runs_eur(sessions)
    evals, recorded = _evals_eur(REPORTS_DIR)
    return {
        "runs_eur": str(runs),
        "evals_eur": str(evals),
        "total_eur": str(runs + evals),
        "budget_eur": settings.llm_budget_eur,
        "evals_note": None if recorded else NOT_RECORDED,
    }


# --- the router -------------------------------------------------------------------------------

Admin = Annotated[User, Depends(require_admin)]
Store = Annotated[SettingsStore, Depends(get_store)]
Config = Annotated[ModelsConfig, Depends(get_models_config)]

router = APIRouter(prefix=BASE, tags=["admin"])


def _role(role: str) -> Role:
    if role not in ROLES:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no role {role!r}")
    return role


def _prompt(prompt_id: str) -> str:
    if prompt_id not in BY_ID:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no prompt {prompt_id!r}")
    return prompt_id


def _append(store: SettingsStore, kind: Any, key: str, **kw: Any) -> StoredVersion:
    try:
        return store.append(kind, key, **kw)
    except SQLAlchemyError as error:
        log.error("model setting not stored: %s", type(error).__name__)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="the settings store is unavailable (is migration 0022 applied?)",
        ) from None


def _refuse(error: Refused) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error))


@router.get("")
def view(
    _admin: Admin,
    store: Store,
    config: Config,
    settings: Annotated[Settings, Depends(get_settings)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> dict[str, Any]:
    roles = _roles(config, store)
    stored = store.latest_all("prompt")
    prompts = [
        prompt_entry(resolve_prompt(p.prompt_id, stored.get(p.prompt_id)), stored.get(p.prompt_id))
        for p in CATALOG
    ]
    effective = effective_config(config, roles)
    return {
        "roles": [role_entry(roles[r]) for r in ROLES],
        "prompts": prompts,
        "judges": [
            {
                "role": judge,
                "judged_roles": list(judged),
                "provider": roles[judge].provider,
                "model": roles[judge].model,
            }
            for judge, judged in JUDGED.items()
        ],
        "e6_candidates": _e6_candidates(config),
        "prices": {
            p: {m: price.model_dump() for m, price in models.items()}
            for p, models in effective.prices.items()
        },
        "spend": spend(settings, sessions),
    }


@router.put("/roles/{role}")
def change_role(
    role: str, body: RoleChange, admin: Admin, store: Store, config: Config
) -> dict[str, Any]:
    name = _role(role)
    value: dict[str, Any] = {"provider": body.provider, "model": body.model}
    if body.price is not None:
        value["price"] = body.price.model_dump()
    proposed = StoredVersion(
        0, "role", name, value, False, body.reason, admin.id, datetime.now(UTC)
    )
    roles = {**_roles(config, store), name: resolve_role(config, name, proposed)}
    try:
        check_role(config, roles)
    except Refused as error:
        raise _refuse(error) from None
    stored = _append(store, "role", name, value=value, reason=body.reason, by=admin.id)
    return role_entry(resolve_role(config, name, stored))


@router.post("/roles/{role}/reset")
def reset_role(
    role: str, body: Reset, admin: Admin, store: Store, config: Config
) -> dict[str, Any]:
    name = _role(role)
    roles = {**_roles(config, store), name: resolve_role(config, name, None)}
    try:
        check_role(config, roles)
    except Refused as error:
        raise _refuse(error) from None
    stored = _append(store, "role", name, value=None, reason=body.reason, by=admin.id)
    return role_entry(resolve_role(config, name, stored))


@router.get("/roles/{role}/history")
def role_history(role: str, _admin: Admin, store: Store) -> list[dict[str, Any]]:
    name = _role(role)
    return [
        {
            **_history(v),
            "provider": v.value.get("provider") if v.value else None,
            "model": v.value.get("model") if v.value else None,
            "price": v.value.get("price") if v.value else None,
        }
        for v in store.history("role", name)
    ]


@router.put("/prompts/{prompt_id}")
def change_prompt(prompt_id: str, body: PromptChange, admin: Admin, store: Store) -> dict[str, Any]:
    key = _prompt(prompt_id)
    default = resolve_prompt(key, None)
    part = body.part or default.editable.name
    named = [p for p in default.parts if p.name == part]
    if not named:
        raise _refuse(Refused(f"prompt {key} has no part {part!r}"))
    if not named[0].editable:
        raise _refuse(
            Refused(
                f"the part {part!r} of {key} is fixed (the data rules, the tool-result rule and "
                "the reply's schema are never editable); only its editable part can change"
            )
        )
    value = {"part": part, "text": body.text}
    stored = _append(store, "prompt", key, value=value, reason=body.reason, by=admin.id)
    return prompt_entry(resolve_prompt(key, stored), stored)


@router.post("/prompts/{prompt_id}/reset")
def reset_prompt(prompt_id: str, body: Reset, admin: Admin, store: Store) -> dict[str, Any]:
    key = _prompt(prompt_id)
    stored = _append(store, "prompt", key, value=None, reason=body.reason, by=admin.id)
    return prompt_entry(resolve_prompt(key, stored), stored)


@router.get("/prompts/{prompt_id}/history")
def prompt_history(prompt_id: str, _admin: Admin, store: Store) -> list[dict[str, Any]]:
    key = _prompt(prompt_id)
    return [
        {
            **_history(v),
            "part": v.value.get("part") if v.value else None,
            "text": v.value.get("text") if v.value else None,
        }
        for v in store.history("prompt", key)
    ]


def _history(version: StoredVersion) -> dict[str, Any]:
    return {
        "version": version.version,
        "by": version.by,
        "at": version.at.isoformat(),
        "reason": version.reason,
        "reset": version.reset,
    }
