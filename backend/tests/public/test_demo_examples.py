"""MKC-43 (feature 61, coordinator ruling 2): the advisor examples as `mkc demo build` stores them.

Pinned (see `stage.py`):

- `mkc demo build [--sites FILE]` (one `mkc demo` block in `mkc/cli.py`) reads a YAML list
  of example sites, each `{id, title, facts}` (`facts` a `SiteFacts`), and writes the JSON
  file `MKC_DEMO_EXAMPLES_FILE`: `{"examples": [{id, title, facts, recommendation}, ...]}`
  in the sites' order. Each `recommendation` is `recommend_site(session, facts)` as JSON: the
  deterministic match over the stored rule table and the approved catalogue, checked by
  `check_citations`, with `legal_reasons` null. No model, embedding or decision client is
  built; no database write. Exit 0 when written, 2 for a bad sites file (nothing written).
- Without `--sites` it builds the shipped default list: at least three examples, unique ids,
  each site of a catalogue operator (`stromnetz-berlin` or `sachsennetze`), the same list on
  every build.
- `GET /api/public/examples` serves an existing file's examples as they are (an override);
  without the file it computes the default sites the same way (decision 155; the computed
  path is tested in `test_demo_computed.py`).

The catalogue and the rules are the advisor's synthetic scenarios (`tests.advisor.scenarios`).
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner, Result

from mkc.advisor.explain import Recommendation, check_citations, recommend_site
from mkc.advisor.facts import SiteFacts
from mkc.advisor.match import load_concepts
from mkc.advisor.rules import sync_rules
from mkc.cli import app as cli
from mkc.db.models import Messkonzept
from mkc.harness.drafts import body_hash
from tests.advisor.scenarios import CATALOGUE, OPERATOR, RULES, facts, pv
from tests.public.stage import PUBLIC_EXAMPLES, app_client, db_writes, spy_on_model_clients

runner = CliRunner()
HASH = "e" * 64
"""The records' `document_hash` column (the bodies' `source.document` is `"d" * 64`)."""
AT = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)
CATALOGUE_OPERATORS = {"stromnetz-berlin", "sachsennetze"}

SITES: list[dict[str, Any]] = [
    {
        "id": "pv-metered",
        "title": "Synthetic house with PV and its own generation meter",
        "facts": facts(pv=pv(generation_metered=True) | {"several_plants": False}),
    },
    {
        "id": "pv-surplus",
        "title": "Synthetic house with PV surplus feed-in",
        "facts": facts(pv=pv()),
    },
    {
        "id": "pv-meter-open",
        "title": "Synthetic house with PV, generation meter not yet known",
        "facts": facts(pv=pv(generation_metered=None), unknown=["pv.generation_metered"]),
    },
]
"""A match (on an inferred code), an ambiguous pair and a conditional result."""


@pytest.fixture
def out(
    engine: Engine,
    sessions: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> Path:
    """The scenario catalogue and rules in the emptied test database; the examples file
    (not built yet) in `tmp_path`."""
    with engine.begin() as conn:
        conn.execute(text("truncate advisor_rule restart identity cascade"))
    with sessions.begin() as session:
        for concept in CATALOGUE:
            body = concept.body.model_dump(mode="json")
            session.add(
                Messkonzept(
                    document_hash=HASH,
                    concept_key=concept.concept_key,
                    body=body,
                    body_hash=body_hash(body),
                    approved_by="user_fixture",
                    approved_at=AT,
                )
            )
        # A sync never stores a human-verified row (as in test_recommend_api.py).
        sync_rules(session, [r for r in RULES if r.status != "human_verified"])
    path = tmp_path / "demo_examples.json"
    monkeypatch.setenv("MKC_DEMO_EXAMPLES_FILE", str(path))
    monkeypatch.setenv("MKC_PUBLIC_RATE_LIMIT_PER_MINUTE", "1000")
    return path


def sites_file(folder: Path, sites: list[dict[str, Any]] = SITES) -> Path:
    path = folder / "demo_sites.yaml"
    rows = [s | {"facts": s["facts"].model_dump(mode="json")} for s in sites]
    path.write_text(yaml.safe_dump(rows, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def build(*args: str) -> Result:
    return runner.invoke(cli, ["demo", "build", *args])


def stored(path: Path) -> list[dict[str, Any]]:
    assert path.is_file(), "mkc demo build wrote no examples file"
    examples = json.loads(path.read_text(encoding="utf-8"))["examples"]
    assert isinstance(examples, list)
    return examples


# --- the build --------------------------------------------------------------------------------


def test_the_build_stores_the_deterministic_recommendation_of_each_site(
    out: Path, sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    result = build("--sites", str(sites_file(tmp_path)))

    assert result.exit_code == 0, result.output
    examples = stored(out)
    assert [e["id"] for e in examples] == [s["id"] for s in SITES]
    with sessions() as session:
        for example, site in zip(examples, SITES, strict=True):
            assert example["title"] == site["title"]
            assert SiteFacts.model_validate(example["facts"]) == site["facts"]
            expected = recommend_site(session, site["facts"]).model_dump(mode="json")
            assert example["recommendation"] == expected
            assert example["recommendation"]["legal_reasons"] is None


def test_every_stored_example_passes_the_citation_check(
    out: Path, sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    assert build("--sites", str(sites_file(tmp_path))).exit_code == 0
    statuses = []
    with sessions() as session:
        concepts = load_concepts(session, OPERATOR)
    for example in stored(out):
        rec = Recommendation.model_validate(example["recommendation"])
        check_citations(rec, concepts)  # raises on a shown concept without its citation
        statuses.append(rec.status)
        for citation in rec.citations:
            assert citation.document == HASH
    assert statuses == ["match", "ambiguous", "conditional"]


def test_an_inferred_code_stays_inferred(out: Path, tmp_path: Path) -> None:
    assert build("--sites", str(sites_file(tmp_path))).exit_code == 0
    [metered] = [e for e in stored(out) if e["id"] == "pv-metered"]
    [shown] = metered["recommendation"]["concepts"]
    assert shown["number"] == "3"
    assert [m["provenance"] for m in shown["lbs"]] == ["inferred"]


def test_the_build_makes_no_model_call_and_no_database_write(
    out: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sites = sites_file(tmp_path)
    calls = spy_on_model_clients(monkeypatch)

    with db_writes() as writes:
        result = build("--sites", str(sites))

    assert result.exit_code == 0, result.output
    assert (calls, writes) == ([], [])
    assert len(stored(out)) == len(SITES)


def test_a_bad_sites_file_writes_nothing(out: Path, tmp_path: Path) -> None:
    assert build("--sites", str(sites_file(tmp_path))).exit_code == 0
    before = out.read_bytes()
    bad = tmp_path / "bad.yaml"
    bad.write_text(
        yaml.safe_dump([{"id": "x", "title": "Synthetic", "facts": {"operator_id": ""}}]),
        encoding="utf-8",
    )

    result = build("--sites", str(bad))

    assert result.exit_code == 2, result.output
    assert out.read_bytes() == before


def test_the_default_sites_are_a_fixed_list_of_catalogue_sites(out: Path) -> None:
    result = build()

    assert result.exit_code == 0, result.output
    examples = stored(out)
    assert len(examples) >= 3
    ids = [e["id"] for e in examples]
    assert len(set(ids)) == len(ids)
    assert all(isinstance(e["title"], str) and e["title"].strip() for e in examples)
    operators = {SiteFacts.model_validate(e["facts"]).operator_id for e in examples}
    assert operators and operators <= CATALOGUE_OPERATORS
    assert build().exit_code == 0
    assert [e["id"] for e in stored(out)] == ids  # fixed: the same list on every build


# --- the route ---------------------------------------------------------------------------------


def test_the_route_serves_the_built_examples_as_they_are(
    out: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert build("--sites", str(sites_file(tmp_path))).exit_code == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    data["examples"][0]["title"] = "Synthetic title changed in the file"
    out.write_text(json.dumps(data), encoding="utf-8")
    calls = spy_on_model_clients(monkeypatch)  # before the app: a client built there counts
    api = app_client()

    response = api.get(PUBLIC_EXAMPLES)

    assert response.status_code == 200, response.text
    assert response.json() == {"examples": data["examples"]}
    assert calls == []
