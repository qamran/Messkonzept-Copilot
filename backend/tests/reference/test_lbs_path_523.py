"""MKC-523 (ruling A-1): one resolver for the Codeliste file, used by every reader.

`MKC_LBS_FILE`, else the repo file `backend/data/lbs_structures.yaml`. In the image the repo
default points into the venv, where nothing is (the ticket's evidence), so a reader that
ignores the setting fails there. Each test names a file of its own through the setting (a
subset of the structures, a marked edition) and checks the reader's output shows that file,
and that the repo file was never opened.

Readers: `mkc-load-lbs` (`mkc.reference.sync.main`), `load_lbs()` with no argument (as
`validate_draft` in `mkc.extraction.operations` calls it; its own test is in
`tests/extraction/test_validate_draft_lbs_file_523.py`), E2's `fitting` (`mkc.eval.e2`) and
`mkc.advisor.rules`.

Assumed interface: `mkc.reference.lbs.lbs_path() -> Path`; `load_lbs()` and
`load_lbs_source()` with no argument resolve it when they are called;
`mkc.advisor.rules.lbs_path` stays importable (the advisor's API, CLI and drafting use it).
"""

import importlib
import inspect
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from tests.eval.bench import GENERATION, concept, key, module, stated
from tests.extraction.validation import rationale_reply
from tests.harness.test_loop import client_for
from tests.models.fakes import ai, fake
from tests.reference.lbs_file import EDITION, REPO_FILE, repo_reads, write_lbs

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
CONSUMPTION = "9992000000026"  # Verbrauch mit einer Messlokation: no generation, so no fit
FLAT_RATE = "9992000000018"
SUBSET = (CONSUMPTION, FLAT_RATE)
READERS = ("mkc.reference.sync", "mkc.extraction.operations", "mkc.eval.e2", "mkc.advisor.rules")


@pytest.fixture
def no_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MKC_LBS_FILE", raising=False)


# --- the resolver ---------------------------------------------------------------------------


def test_the_resolver_is_in_reference_lbs_and_follows_the_setting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, no_setting: None
) -> None:
    lbs = importlib.import_module("mkc.reference.lbs")
    assert hasattr(lbs, "lbs_path"), "mkc.reference.lbs needs the resolver lbs_path()"
    assert Path(lbs.lbs_path()).resolve() == REPO_FILE
    monkeypatch.setenv("MKC_LBS_FILE", str(tmp_path / "named.yaml"))
    assert Path(lbs.lbs_path()) == tmp_path / "named.yaml"


def test_the_advisor_and_the_reference_resolve_the_same_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, no_setting: None
) -> None:
    lbs = importlib.import_module("mkc.reference.lbs")
    rules = importlib.import_module("mkc.advisor.rules")
    assert hasattr(lbs, "lbs_path"), "mkc.reference.lbs needs the resolver lbs_path()"
    assert Path(rules.lbs_path()) == Path(lbs.lbs_path())
    monkeypatch.setenv("MKC_LBS_FILE", str(tmp_path / "named.yaml"))
    assert Path(rules.lbs_path()) == Path(lbs.lbs_path()) == tmp_path / "named.yaml"


@pytest.mark.parametrize("name", READERS)
def test_no_reader_resolves_the_file_on_its_own(name: str) -> None:
    """One resolver: the readers neither name the repo default nor read the setting."""
    source = inspect.getsource(importlib.import_module(name))
    assert "DEFAULT_PATH" not in source, f"{name} names the repo default; use lbs_path()"
    assert "lbs_file" not in source, f"{name} reads MKC_LBS_FILE itself; use lbs_path()"


# --- load_lbs() with no argument (validate_draft's call) ------------------------------------


def test_load_lbs_with_no_argument_reads_the_setting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from mkc.reference.lbs import load_lbs, load_lbs_source

    monkeypatch.setenv("MKC_LBS_FILE", str(write_lbs(tmp_path, SUBSET)))
    opened = repo_reads(monkeypatch)
    assert sorted(s.code for s in load_lbs()) == sorted(SUBSET)
    assert load_lbs_source().edition == EDITION
    assert opened == [], "the repo file was read although MKC_LBS_FILE names another"


def test_a_missing_file_named_by_the_setting_is_an_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """No silent fallback to the repo file when the setting names a file that is not there."""
    from mkc.reference.lbs import load_lbs

    monkeypatch.setenv("MKC_LBS_FILE", str(tmp_path / "missing.yaml"))
    with pytest.raises(FileNotFoundError):
        load_lbs()


def test_load_lbs_with_no_setting_reads_the_repo_file(no_setting: None) -> None:
    """Guard: outside the image the repo file is still the default."""
    from mkc.reference.lbs import load_lbs

    assert len(load_lbs()) == 15


# --- mkc-load-lbs ---------------------------------------------------------------------------


def _clear(url: URL) -> None:
    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            conn.execute(text("delete from lbs_structure"))
    finally:
        engine.dispose()


def test_mkc_load_lbs_reads_the_setting(
    database_env: URL,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from mkc.reference.sync import main

    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    _clear(database_env)  # the test database lives for the whole session
    monkeypatch.setenv("MKC_LBS_FILE", str(write_lbs(tmp_path, SUBSET)))
    opened = repo_reads(monkeypatch)
    try:
        assert main() == 0
        out = capsys.readouterr().out
        engine = create_engine(database_env)
        try:
            with engine.connect() as conn:
                codes = conn.execute(text("select code from lbs_structure")).scalars().all()
                versions = conn.execute(text("select version from lbs_structure")).scalars().all()
        finally:
            engine.dispose()
    finally:
        _clear(database_env)
    assert f"lbs_structure: 2 rows from {EDITION}" in out, out
    assert sorted(codes) == sorted(SUBSET)
    assert all(EDITION in v for v in versions), versions
    assert opened == [], "mkc-load-lbs read the repo file although MKC_LBS_FILE names another"


# --- E2's fitting -----------------------------------------------------------------------------


def _e2_candidates(monkeypatch: pytest.MonkeyPatch, path: Path) -> tuple[list[str], int]:
    """E2's inference on a draft that fits 9992000000133 in the repo file."""
    monkeypatch.setenv("MKC_LBS_FILE", str(path))
    model = fake(*(ai(rationale_reply()) for _ in range(3)))
    e2 = module("e2")
    cases = e2.e2_cases({key("5.1"): concept("5.1", lbs=[stated(GENERATION)])})
    result = e2.run_e2(cases, e2.model_infer(client_for(model)))
    return result.cases[0].candidates, len(model.seen)


def test_e2_fitting_reads_the_setting(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The named file holds no structure the draft fits: no candidate, so no model call."""
    candidates, calls = _e2_candidates(monkeypatch, write_lbs(tmp_path, SUBSET))
    assert candidates == [], "E2 found candidates in the repo file, not in MKC_LBS_FILE's"
    assert calls == 0


def test_e2_fitting_never_opens_the_repo_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = write_lbs(tmp_path)  # every structure: the same candidates as from the repo file
    opened = repo_reads(monkeypatch)
    candidates, _ = _e2_candidates(monkeypatch, path)
    assert GENERATION in candidates
    assert opened == [], "E2 read the repo file although MKC_LBS_FILE names another"


# --- the advisor (already follows the setting: a guard) -------------------------------------


def test_the_advisor_codeliste_reads_the_setting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from mkc.advisor.rules import codeliste

    monkeypatch.setenv("MKC_LBS_FILE", str(write_lbs(tmp_path, SUBSET, name="advisor.yaml")))
    opened = repo_reads(monkeypatch)
    assert codeliste() == frozenset(SUBSET)
    assert opened == []
