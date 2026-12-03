"""MKC-43 (decision 155, development agent): the examples route computes the default sites.

Nothing is stored in the pod: without a stored file `GET /api/public/examples` runs the
deterministic `recommend_site` per default site against the live catalogue and rule table,
keeps the result per app for `MKC_DEMO_EXAMPLES_CACHE_SECONDS`, builds no model client and
writes nothing. A stored file, while it exists, is served instead.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.advisor.explain import CitationError, recommend_site
from mkc.api import public
from mkc.api.public import DemoSite, ExamplesCache
from tests.public.stage import PUBLIC_EXAMPLES, app_client, db_writes, spy_on_model_clients
from tests.public.test_demo_examples import SITES, build, out, sites_file

__all__ = ["out"]

DEMO_SITES = tuple(DemoSite.model_validate(site) for site in SITES)
IDS = [site.id for site in DEMO_SITES]


@pytest.fixture
def scenario_sites(out: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The scenario catalogue (fixture `out`), with its three sites as the default list."""
    monkeypatch.setattr(public, "DEFAULT_SITES", DEMO_SITES)
    return out


def served() -> list[dict[str, Any]]:
    response = app_client().get(PUBLIC_EXAMPLES)
    assert response.status_code == 200, response.text
    examples = response.json()["examples"]
    assert isinstance(examples, list)
    return examples


def test_the_route_computes_the_deterministic_recommendation_of_each_default_site(
    scenario_sites: Path, sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = spy_on_model_clients(monkeypatch)

    with db_writes() as writes:
        examples = served()

    assert not scenario_sites.exists()  # nothing stored
    assert (calls, writes) == ([], [])
    assert [e["id"] for e in examples] == IDS
    statuses = [e["recommendation"]["status"] for e in examples]
    assert statuses == ["match", "ambiguous", "conditional"]
    with sessions() as session:
        for example, site in zip(examples, DEMO_SITES, strict=True):
            assert example["title"] == site.title
            assert example["facts"] == site.facts.model_dump(mode="json")
            expected = recommend_site(session, site.facts).model_dump(mode="json")
            assert example["recommendation"] == expected
            assert example["recommendation"]["legal_reasons"] is None


def test_the_route_and_the_build_give_the_same_json(scenario_sites: Path, tmp_path: Path) -> None:
    computed = served()

    assert build("--sites", str(sites_file(tmp_path))).exit_code == 0

    assert json.loads(scenario_sites.read_text(encoding="utf-8")) == {"examples": computed}


def test_a_stored_file_wins_until_it_is_removed(scenario_sites: Path) -> None:
    scenario_sites.write_text(json.dumps({"examples": [{"id": "stored"}]}), encoding="utf-8")
    api = app_client()

    assert api.get(PUBLIC_EXAMPLES).json() == {"examples": [{"id": "stored"}]}
    scenario_sites.unlink()
    assert [e["id"] for e in api.get(PUBLIC_EXAMPLES).json()["examples"]] == IDS


@pytest.mark.parametrize("content", ["not json", '{"examples": 3}', "[]", "{}"])
def test_a_broken_stored_file_falls_back_to_the_computed_examples(
    scenario_sites: Path, content: str
) -> None:
    scenario_sites.write_text(content, encoding="utf-8")

    assert [e["id"] for e in served()] == IDS


def test_a_site_that_fails_its_citation_check_is_left_out(
    scenario_sites: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = public.recommend_site

    def failing(session: Session, facts: Any) -> Any:
        if facts == DEMO_SITES[1].facts:
            raise CitationError("synthetic: a shown concept without its citation")
        return real(session, facts)

    monkeypatch.setattr(public, "recommend_site", failing)

    assert [e["id"] for e in served()] == [IDS[0], IDS[2]]


def test_the_computed_examples_are_kept_per_app_for_the_cache_time(
    scenario_sites: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runs: list[int] = []
    real = public.computed_examples

    def counted() -> list[dict[str, Any]]:
        runs.append(1)
        return real()

    monkeypatch.setattr(public, "computed_examples", counted)
    monkeypatch.setenv("MKC_DEMO_EXAMPLES_CACHE_SECONDS", "300")
    api = app_client()

    first = api.get(PUBLIC_EXAMPLES).json()
    assert api.get(PUBLIC_EXAMPLES).json() == first
    assert len(runs) == 1
    app_client().get(PUBLIC_EXAMPLES)  # another app has its own cache
    assert len(runs) == 2

    monkeypatch.setenv("MKC_DEMO_EXAMPLES_CACHE_SECONDS", "0")
    uncached = app_client()
    uncached.get(PUBLIC_EXAMPLES)
    uncached.get(PUBLIC_EXAMPLES)
    assert len(runs) == 4


def test_the_cache_expires_and_never_keeps_a_failure() -> None:
    now = [1000.0]
    cache = ExamplesCache(300, clock=lambda: now[0])
    values = iter([[{"id": "a"}], [{"id": "b"}]])

    def boom() -> list[dict[str, Any]]:
        raise RuntimeError("database down")

    with pytest.raises(RuntimeError):
        cache.get(boom)
    assert cache.get(lambda: next(values)) == [{"id": "a"}]
    now[0] += 299.9
    assert cache.get(boom) == [{"id": "a"}]  # still kept: not computed
    now[0] += 0.1
    assert cache.get(lambda: next(values)) == [{"id": "b"}]


# --- the build command's edges ----------------------------------------------------------------


def test_the_build_needs_a_target(scenario_sites: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MKC_DEMO_EXAMPLES_FILE")

    assert build().exit_code == 2


def test_the_build_writes_to_out(scenario_sites: Path, tmp_path: Path) -> None:
    target = tmp_path / "preview" / "examples.json"

    result = build("--sites", str(sites_file(tmp_path)), "--out", str(target))

    assert result.exit_code == 0, result.output
    assert len(json.loads(target.read_text(encoding="utf-8"))["examples"]) == len(SITES)
    assert not scenario_sites.exists()
    assert list(target.parent.iterdir()) == [target]  # no partial file left


@pytest.mark.parametrize("sites", [[], [SITES[0], SITES[0]]], ids=["empty", "repeated id"])
def test_an_empty_or_repeating_sites_file_is_refused(
    scenario_sites: Path, tmp_path: Path, sites: list[dict[str, Any]]
) -> None:
    result = build("--sites", str(sites_file(tmp_path, sites)))

    assert result.exit_code == 2, result.output
    assert not scenario_sites.exists()


def test_the_default_sites_are_synthetic_berlin_sites() -> None:
    ids = [site.id for site in public.DEFAULT_SITES]
    assert len(set(ids)) == len(ids) >= 3
    for site in public.DEFAULT_SITES:
        assert site.facts.operator_id == "stromnetz-berlin"
        assert site.title.startswith("Synthetic")
