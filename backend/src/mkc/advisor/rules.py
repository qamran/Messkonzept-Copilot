"""The advisor's rule table (MKC-37, features 53 and 54, decisions 108 to 110).

A rule row says which site facts (`when`) lead to which LBS codes (`lbs`) and which drawn
concepts (`concept` needs). Rows come from three places (new ruling 1, 01.12.2026):

- `derived`: built by code from verified data, the approved catalogue and the Codeliste
  (`mkc.advisor.derive`); bound to its concept by `concept_key`; no human needed;
- drafted: a prose condition drafted by one model and checked by a model of another family
  (`mkc.advisor.drafting`): `machine_verified` when both agree and the quote is on the cited
  page, else `needs_review`;
- `human_verified`: a `needs_review` row a signed-in admin verified in the product
  (`verify_rule`), with who and when.

A `machine_verified` row can be sent back to review (`send_to_review`, decision 110); the row
then records who sent it and when. No module here calls a model, the network or the drafting
code: the matcher's imports are checked (`tests/advisor/test_match_no_llm.py`).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any, Literal, Self, get_args

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from mkc.config import data_path, get_settings
from mkc.db.models import AdvisorRule
from mkc.extraction.draft import ComponentKind, Purpose
from mkc.reference.lbs import lbs_path as lbs_path
from mkc.reference.lbs import load_lbs

RULES_FILE = Path(__file__).resolve().parents[3] / "data" / "rules.yaml"
"""The drafted prose rows (ruling E): derived rows are computed at sync time instead."""

RuleStatus = Literal["derived", "machine_verified", "needs_review", "human_verified"]
RULE_STATUSES: tuple[RuleStatus, ...] = get_args(RuleStatus)
USABLE_STATUSES: tuple[RuleStatus, ...] = ("derived", "machine_verified", "human_verified")
"""The statuses `match` uses; a `needs_review` row never counts (new ruling 1 (e))."""

ID_PATTERN = r"^[a-z0-9][a-z0-9-]*$"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def rules_path() -> Path:
    """The drafted rows' file: `MKC_RULES_FILE`, else `RULES_FILE`, else the image's
    (MKC-537, decision 267)."""
    return data_path(get_settings().rules_file, RULES_FILE, "MKC_RULES_FILE")


@cache
def _codes(path: Path) -> frozenset[str]:
    return frozenset(s.code for s in load_lbs(path))


def codeliste() -> frozenset[str]:
    """The Codeliste codes (`lbs_path()`)."""
    return _codes(lbs_path())


class RuleWhen(_Strict):
    """Site conditions; `None` means any value."""

    pv: bool | None = None
    feed_in: Literal["surplus", "full"] | None = None
    generation_metered: bool | None = None
    several_plants: bool | None = None
    delimitation: bool | None = None
    battery: bool | None = None
    battery_inverter: Literal["shared", "separate"] | None = None
    sve: bool | None = None
    sve_modul14a: Literal[1, 2] | None = None
    extra_households: bool | None = None

    def conditions(self) -> dict[str, Any]:
        """The conditions that are set."""
        return self.model_dump(exclude_none=True)


class ConceptNeeds(_Strict):
    """What a concept's drawing must (and must not) show for the rule to point at it."""

    meter_purposes: list[Purpose] = Field(default_factory=list)
    no_meter_purposes: list[Purpose] = Field(default_factory=list)
    components: list[ComponentKind] = Field(default_factory=list)
    no_components: list[ComponentKind] = Field(default_factory=list)


class RuleBody(_Strict):
    """What a reviewer may change: never status, provenance or verifier."""

    title: str = Field(min_length=1)
    when: RuleWhen
    lbs: list[str] = Field(min_length=1)
    concept: ConceptNeeds = Field(default_factory=ConceptNeeds)

    @field_validator("title")
    @classmethod
    def _title(cls, title: str) -> str:
        if not title.strip():
            raise ValueError("the title is blank")
        return title

    @field_validator("lbs")
    @classmethod
    def _codes(cls, lbs: list[str]) -> list[str]:
        unknown = [code for code in lbs if code not in codeliste()]
        if unknown:
            raise ValueError(f"LBS codes not in the Codeliste: {unknown}")
        return lbs

    @model_validator(mode="after")
    def _one_condition(self) -> Self:
        if not self.when.conditions():
            raise ValueError("a rule needs at least one condition")
        return self

    def body(self) -> "RuleBody":
        """Only the reviewable part (a `Rule` without its status and provenance)."""
        return RuleBody.model_validate(self.model_dump(include=set(RuleBody.model_fields)))


QUOTE_MAX = 300
"""The longest stored quote (coordinator ruling 3: facts with page references, as for gold)."""


class Citation(_Strict):
    document: str = Field(min_length=1)
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=QUOTE_MAX)


class Provenance(_Strict):
    sources: list[str] = Field(min_length=1)
    drafted_by: str | None = None
    checked_by: str | None = None
    citation: Citation | None = None

    @field_validator("sources")
    @classmethod
    def _sources(cls, sources: list[str]) -> list[str]:
        if any(not s.strip() for s in sources):
            raise ValueError("a source is blank")
        return sources


def _blank(value: str | None) -> bool:
    return value is None or not value.strip()


class Rule(RuleBody):
    """One row of the rule table.

    `concept_key` binds a row to one catalogue concept (derived and drafted rows); a row
    without it is general and applies to every concept that meets its `lbs` and needs.
    """

    id: str = Field(pattern=ID_PATTERN)
    status: RuleStatus
    provenance: Provenance
    concept_key: str | None = Field(default=None, min_length=1)
    verified_by: str | None = None
    verified_at: datetime | None = None
    edited: bool = False
    review_requested_by: str | None = None
    review_requested_at: datetime | None = None
    review_reason: str | None = None
    """Why a drafted row needs review (the checker's reason, a failed citation, a
    contradiction with the derived row); kept after a human verifies it."""

    @model_validator(mode="after")
    def _status_rules(self) -> Self:
        p = self.provenance
        if self.status == "derived" and (p.drafted_by or p.checked_by or p.citation):
            raise ValueError("a derived row has no model ids and no citation")
        if self.status == "machine_verified" and not (p.drafted_by and p.checked_by and p.citation):
            raise ValueError("a machine-verified row names its drafter, checker and citation")
        if self.status == "needs_review" and not (p.drafted_by and p.citation):
            raise ValueError("a needs_review row names its drafter and citation")
        human = self.status == "human_verified"
        if human != (not _blank(self.verified_by) and self.verified_at is not None):
            raise ValueError("only a human-verified row has a verifier and a time, and needs both")
        if self.verified_by is not None and _blank(self.verified_by):
            raise ValueError("the verifier is blank")
        if self.edited and not human:
            raise ValueError("only a human-verified row can be edited")
        requested = (self.review_requested_by, self.review_requested_at)
        if any(v is not None for v in requested):
            if _blank(self.review_requested_by) or self.review_requested_at is None:
                raise ValueError("a review request needs who and when")
            if self.status not in ("needs_review", "human_verified"):
                raise ValueError("only a row in or after review records a review request")
        if self.review_reason is not None and self.status not in ("needs_review", "human_verified"):
            raise ValueError("only a row in or after review has a review reason")
        return self

    @property
    def touched_by_a_human(self) -> bool:
        """Verified or sent to review by a person: a sync never overwrites it."""
        return self.status == "human_verified" or self.review_requested_by is not None


class RulesFileError(ValueError):
    """`rules.yaml` is malformed, has a duplicate id or a row only a human may make."""


def load_rules_file(path: Path | None = None) -> list[Rule]:
    """The rows of `rules.yaml` (default: `rules_path()`, MKC-537), in file order. A human
    verifies rows in the product only, so a human-verified, edited or sent-to-review row is
    refused."""
    path = rules_path() if path is None else path
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise RulesFileError(f"{path}: {error}") from error
    raw = data.get("rules") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        raise RulesFileError(f"{path}: top level must be `rules: [...]`")
    rules: list[Rule] = []
    for i, row in enumerate(raw):
        try:
            rule = Rule.model_validate(row)
        except ValidationError as error:
            raise RulesFileError(f"{path}: rules[{i}]: {error}") from error
        if rule.touched_by_a_human or rule.verified_by is not None or rule.edited:
            raise RulesFileError(f"{path}: rules[{i}] ({rule.id}): only a human verifies a row")
        rules.append(rule)
    ids = [r.id for r in rules]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise RulesFileError(f"{path}: duplicate ids {duplicates}")
    return rules


# --- the table ---------------------------------------------------------------------------


class UnknownRuleError(LookupError):
    """No row with this id."""


class NotReviewableError(ValueError):
    """The row's status does not allow this action."""


def _to_row(rule: Rule, row: AdvisorRule) -> AdvisorRule:
    row.concept_key = rule.concept_key
    row.status = rule.status
    row.body = rule.body().model_dump(mode="json")
    row.provenance = rule.provenance.model_dump(mode="json")
    row.verified_by = rule.verified_by
    row.verified_at = rule.verified_at
    row.edited = rule.edited
    row.review_requested_by = rule.review_requested_by
    row.review_requested_at = rule.review_requested_at
    row.review_reason = rule.review_reason
    return row


def _from_row(row: AdvisorRule) -> Rule:
    return Rule.model_validate(
        row.body
        | {
            "id": row.id,
            "status": row.status,
            "provenance": row.provenance,
            "concept_key": row.concept_key,
            "verified_by": row.verified_by,
            "verified_at": row.verified_at,
            "edited": row.edited,
            "review_requested_by": row.review_requested_by,
            "review_requested_at": row.review_requested_at,
            "review_reason": row.review_reason,
        }
    )


@dataclass(frozen=True)
class SyncResult:
    added: int
    replaced: int
    kept: int
    """Rows a human verified or sent to review: left as they are."""


def sync_rules(session: Session, rules: Sequence[Rule]) -> SyncResult:
    """Add new rows and replace stored ones, except rows a human verified or sent to review.

    Refuses (`ValueError`, nothing written) an incoming row that a human would have to make.
    """
    for rule in rules:
        if rule.touched_by_a_human or rule.verified_by is not None:
            raise ValueError(f"{rule.id}: only a human verifies a row, never a sync")
    added = replaced = kept = 0
    for rule in rules:
        row = session.get(AdvisorRule, rule.id, with_for_update=True)
        if row is None:
            session.add(_to_row(rule, AdvisorRule(id=rule.id)))
            added += 1
        elif _from_row(row).touched_by_a_human:
            kept += 1
        else:
            _to_row(rule, row)
            replaced += 1
    session.flush()
    return SyncResult(added=added, replaced=replaced, kept=kept)


def load_rules(session: Session) -> list[Rule]:
    """Every row, ordered by id."""
    rows = session.scalars(select(AdvisorRule).order_by(AdvisorRule.id))
    return [_from_row(row) for row in rows]


def _locked(session: Session, rule_id: str) -> tuple[AdvisorRule, Rule]:
    row = session.get(AdvisorRule, rule_id, with_for_update=True)
    if row is None:
        raise UnknownRuleError(rule_id)
    return row, _from_row(row)


def verify_rule(
    session: Session, rule_id: str, body: RuleBody, verified_by: str, at: datetime
) -> Rule:
    """A human verifies a `needs_review` row, as drafted or corrected. The id, provenance and
    any review request stay; `edited` says whether the body changed."""
    if _blank(verified_by):
        raise ValueError("a verified row needs a verifier")
    row, stored = _locked(session, rule_id)
    if stored.status != "needs_review":
        raise NotReviewableError(f"{rule_id} is {stored.status}; only needs_review rows")
    body = body.body()
    verified = Rule.model_validate(
        stored.model_dump()
        | body.model_dump()
        | {
            "status": "human_verified",
            "verified_by": verified_by,
            "verified_at": at,
            "edited": body != stored.body(),
        }
    )
    _to_row(verified, row)
    session.flush()
    return verified


def send_to_review(session: Session, rule_id: str, requested_by: str, at: datetime) -> Rule:
    """Decision 110: a `machine_verified` row goes back to `needs_review`, with who and when.
    Derived rows follow the catalogue and are corrected there."""
    if _blank(requested_by):
        raise ValueError("a review request needs who sent it")
    row, stored = _locked(session, rule_id)
    if stored.status != "machine_verified":
        raise NotReviewableError(f"{rule_id} is {stored.status}; only machine_verified rows")
    pending = Rule.model_validate(
        stored.model_dump()
        | {"status": "needs_review", "review_requested_by": requested_by, "review_requested_at": at}
    )
    _to_row(pending, row)
    session.flush()
    return pending
