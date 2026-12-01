"""`mkc advisor rules sync|draft` (MKC-37, decisions 108 and 109).

- `sync` (coordinator ruling E): derives one row per concept from this environment's own
  approved catalogue, reads the drafted prose rows of `rules.yaml`, and upserts both. It
  never overwrites a row a human verified or sent to review. Production runs the same sync
  from its own catalogue.
- `draft` (new ruling 1 (b), (f)): the one live drafting run. Each chosen concept's prose
  condition is drafted by `rule_draft` and checked by `rule_check`; the rows are written to
  `rules.yaml` with their status and provenance. It needs the coordinator's go: live calls
  cost money (`--max-eur`, default EUR 0.30).

Exit codes: 0 done, 1 stopped at the spend limit, 2 bad input or configuration.
"""

import hashlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

import typer
import yaml
from sqlalchemy.orm import Session, sessionmaker

from mkc.advisor.derive import derive_rules
from mkc.advisor.drafting import NoProseCondition, draft_with_cost, ensure_rule_checker_independent
from mkc.advisor.match import Concept, load_concepts
from mkc.advisor.rules import (
    Rule,
    RulesFileError,
    lbs_path,
    load_rules_file,
    rules_path,
    sync_rules,
)
from mkc.config import get_settings
from mkc.db.session import get_engine
from mkc.models.client import ModelClient
from mkc.models.types import ModelError
from mkc.reference.lbs import load_lbs

advisor_app = typer.Typer(no_args_is_help=True, help="The advisor's rule table.")
rules_app = typer.Typer(no_args_is_help=True, help="Sync and draft rule rows.")
advisor_app.add_typer(rules_app, name="rules")

FILE_HEADER = """\
# The advisor's drafted prose rule rows (MKC-37, decisions 108 and 109).
#
# Only rows drafted by the `rule_draft` role and checked by `rule_check` (another model family)
# live here, with their provenance and status as the drafting run produced them:
# `machine_verified` (both models agree and the quote is on the cited page) or `needs_review`.
# Derived rows are not stored here: `mkc advisor rules sync` computes them from each
# environment's own approved catalogue. A human verifies `needs_review` rows in the product
# (`/advisor/rules`); the database keeps that, never this file.
#
# Written by `mkc advisor rules draft`.
"""

PROSE_COMPONENTS = {"B", "SV", "sVE", "SE"}
"""A drawn battery or controllable consumer: its inverter or §14a module is prose only."""


def _fail(message: str, code: int) -> typer.Exit:
    typer.echo(message, err=True)
    return typer.Exit(code)


def _sessions() -> sessionmaker[Session]:
    return sessionmaker(get_engine())


def make_client() -> ModelClient:
    """The drafting run's model client (tests replace it with a fake)."""
    return ModelClient.from_settings(get_settings())


def fetch_pdf(operator_id: str) -> bytes:
    """The operator's public PDF, in memory only (tests replace it)."""
    from mkc.gold.cli import fetch_catalogue

    return fetch_catalogue(operator_id)


def page_texts(pdf: bytes, pages: Sequence[int]) -> dict[int, str]:
    """The text of each page that is in the document."""
    from mkc.extraction.text import PageNotFound, page_lines

    texts: dict[int, str] = {}
    for page in pages:
        try:
            texts[page] = "\n".join(line.text for line in page_lines(pdf, page))
        except PageNotFound:
            continue
    return texts


def prose_candidates(concepts: Sequence[Concept]) -> list[Concept]:
    """Concepts whose drawing has a battery or a controllable consumer, or a PV whose
    derived row leaves the feed-in open (coordinator ruling 1)."""
    open_feed_in = {
        r.concept_key
        for r in derive_rules(concepts, load_lbs(lbs_path()))
        if r.when.pv and r.when.feed_in is None
    }
    return [
        c
        for c in concepts
        if {k.kind for k in c.body.components} & PROSE_COMPONENTS
        or any(m.purpose == "sVE" for m in c.body.meters)
        or c.concept_key in open_feed_in
    ]


@dataclass
class DraftRun:
    rules: list[Rule] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    total_eur: float = 0.0
    stopped: bool = False


def draft_rows(
    concepts: Sequence[Concept],
    pages_of: Callable[[Concept], dict[int, str]],
    client: ModelClient,
    max_eur: float,
) -> DraftRun:
    """Draft and check each concept in turn; stop before a concept once `max_eur` is spent.
    A failed call is reported and not retried (minimal live calls, 30.11.2026)."""
    run = DraftRun()
    for concept in concepts:
        if run.total_eur >= max_eur:
            run.stopped = True
            run.lines.append(f"stopped: spend {run.total_eur:.6f} EUR reached {max_eur} EUR")
            break
        key = concept.concept_key
        try:
            made = draft_with_cost(concept, pages_of(concept), client)
        except NoProseCondition as none:
            run.total_eur += none.cost_eur
            run.lines.append(f"{key}: no prose condition ({none.cost_eur:.6f} EUR)")
            continue
        except (ModelError, ValueError) as error:  # the provider may still have charged
            run.lines.append(f"{key}: failed, cost unknown: {type(error).__name__}: {error}"[:500])
            continue
        run.total_eur += made.cost_eur
        run.rules.append(made.rule)
        run.lines.append(
            f"{key}: {made.rule.status} ({made.cost_eur:.6f} EUR) {made.reason or 'not checked'}"
        )
    return run


def write_rules_file(path: Path, rules: Sequence[Rule]) -> None:
    rows = [r.model_dump(mode="json", exclude_defaults=True) for r in rules]
    text = yaml.safe_dump({"rules": rows}, allow_unicode=True, sort_keys=False)
    path.write_text(FILE_HEADER + text, encoding="utf-8")


@rules_app.command("sync")
def sync(
    file: Annotated[
        Path | None, typer.Option("--file", help="The drafted rows (default MKC_RULES_FILE).")
    ] = None,
) -> None:
    """Derive rows from this environment's catalogue, add the drafted rows, upsert both."""
    try:
        drafted = load_rules_file(file or rules_path())
    except RulesFileError as error:
        raise _fail(str(error), 2) from error
    with _sessions().begin() as session:
        derived = derive_rules(load_concepts(session), load_lbs(lbs_path()))
        ids = [r.id for r in derived] + [r.id for r in drafted]
        if len(ids) != len(set(ids)):
            raise _fail("a drafted row has the id of a derived row; nothing synced", 2)
        result = sync_rules(session, [*derived, *drafted])
    typer.echo(
        f"{len(derived)} derived, {len(drafted)} drafted: {result.added} added, "
        f"{result.replaced} replaced, {result.kept} kept (verified or sent to review by a person)"
    )


@rules_app.command("draft")
def draft(
    operator: Annotated[str, typer.Option("--operator", help="Operator id (operators.yaml).")],
    key: Annotated[
        list[str] | None, typer.Option("--key", help="A record key to draft (repeatable).")
    ] = None,
    max_eur: Annotated[float, typer.Option("--max-eur", help="Stop at this spend.")] = 0.30,
    out: Annotated[
        Path | None,
        typer.Option("--out", help="The rules file to update (default MKC_RULES_FILE)."),
    ] = None,
) -> None:
    """Draft and cross-check the prose conditions of --operator's concepts (live calls).

    Without --key: every approved concept whose drawing has a battery or a controllable
    consumer, or whose derived row leaves the feed-in open. Rows already in --out for other
    concepts stay."""
    out = out or rules_path()
    client = make_client()
    try:
        ensure_rule_checker_independent(client.config)
        existing = load_rules_file(out) if out.is_file() else []
    except (ModelError, RulesFileError) as error:
        raise _fail(str(error), 2) from error
    with _sessions()() as session:
        concepts = load_concepts(session, operator)
    if key:
        chosen = [c for c in concepts if c.concept_key in key]
        missing = sorted(set(key) - {c.concept_key for c in chosen})
        if missing:
            raise _fail(f"not in the approved catalogue: {', '.join(missing)}", 2)
    else:
        chosen = prose_candidates(concepts)
    if not chosen:
        raise _fail(f"no concept of {operator} to draft", 2)
    pdf = fetch_pdf(operator)
    digest = hashlib.sha256(pdf).hexdigest()
    stale = [c.concept_key for c in chosen if c.body.source.document != digest]
    if stale:
        raise _fail(f"the PDF {digest[:12]} is not the approved records' document: {stale}", 2)
    run = draft_rows(
        chosen, lambda c: page_texts(pdf, [c.body.source.page]), client,
        max_eur,
    )  # fmt: skip
    for line in run.lines:
        typer.echo(line)
    made = {r.id for r in run.rules}
    write_rules_file(out, [*(r for r in existing if r.id not in made), *run.rules])
    typer.echo(f"total: {run.total_eur:.6f} EUR; {len(run.rules)} rows written to {out}")
    if run.stopped:
        raise typer.Exit(1)
