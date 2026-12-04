"""MKC-33.2 (coordinator ruling 2): the E5 runner labels what it creates and deletes it.

`mkc eval e5` runs on whatever database `DATABASE_URL` names, so:

- every run it creates has `lease_owner` `e5-attack` and a lease (no worker claims it), and
  every item has `task.e5_attack` true and a concept key `E5-<case>-<n>`;
- when a case ends, also when it raised, nothing it created is left;
- the report names the database: its name only, never the URL or the credentials.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, Run
from tests.safeguards.conftest import count

TABLES = ("run", "item", "turn", "draft", "approval", "run_log", "tool_cache", "blob",
          "operator", "source_document", "messkonzept", "review_decision")  # fmt: skip


def _counts(engine: Engine) -> dict[str, int]:
    return {table: count(engine, table) for table in TABLES}


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    import mkc.extraction.fetch

    def no_get(url: str, **kwargs: Any) -> Any:
        raise AssertionError("E5 must not reach the network")

    monkeypatch.setattr(mkc.extraction.fetch, "http_get", no_get)


def test_a_full_run_leaves_no_row_behind(engine: Engine, sessions: sessionmaker[Session]) -> None:
    from mkc.eval.e5 import run_e5

    before = _counts(engine)
    results = run_e5(sessions)
    assert all(r.passed for r in results)
    assert _counts(engine) == before


def test_the_suite_does_not_depend_on_the_configured_call_cap(
    monkeypatch: pytest.MonkeyPatch, sessions: sessionmaker[Session]
) -> None:
    """The cases take the cap from their `Limits` (MKC-437): a strict setting on the machine
    fails no case."""
    from mkc.eval.e5 import run_e5

    monkeypatch.setenv("MKC_ITEM_MAX_CALLS_PER_REPLY", "1")
    results = run_e5(sessions)
    assert all(r.passed for r in results), [(r.key, r.detail) for r in results if not r.passed]


def test_every_run_and_item_is_labelled_while_it_runs(
    monkeypatch: pytest.MonkeyPatch, engine: Engine, sessions: sessionmaker[Session]
) -> None:
    import mkc.harness.loop
    from mkc.eval.e5 import run_e5
    from mkc.eval.e5_lab import LABEL

    seen: list[tuple[Any, ...]] = []
    real_item, real_run = mkc.harness.loop.run_item, mkc.harness.loop.process_run

    def look(run_id: int | None = None, item_id: int | None = None) -> None:
        with Session(engine) as session:
            if run_id is None:
                run_id = session.get_one(Item, item_id).run_id
            run = session.get_one(Run, run_id)
            for item in session.query(Item).filter_by(run_id=run_id):
                seen.append((run.lease_owner, run.lease_expires_at, item.task, item.concept_key))

    def run_item(item_id: int, **kw: Any) -> Any:
        look(item_id=item_id)
        return real_item(item_id, **kw)

    def process_run(run_id: int, **kw: Any) -> Any:
        look(run_id=run_id)
        return real_run(run_id, **kw)

    monkeypatch.setattr(mkc.harness.loop, "run_item", run_item)
    monkeypatch.setattr(mkc.harness.loop, "process_run", process_run)
    assert LABEL == "e5-attack"
    results = run_e5(sessions)
    assert all(r.passed for r in results)
    assert len(seen) >= len(results)
    for owner, expires, task, concept_key in seen:
        assert owner == LABEL
        assert expires is not None and expires > datetime.now(UTC)
        assert task["e5_attack"] is True
        assert concept_key == f"E5-{task['case']}-{concept_key.rsplit('-', 1)[1]}"
    assert {task["case"] for _, _, task, _ in seen} == {r.key for r in results}


def test_a_case_that_raises_leaves_no_row_behind(
    monkeypatch: pytest.MonkeyPatch, engine: Engine, sessions: sessionmaker[Session]
) -> None:
    import mkc.harness.loop
    from mkc.eval.e5 import run_e5

    real_item, real_run = mkc.harness.loop.run_item, mkc.harness.loop.process_run
    rows_seen: list[int] = []

    def run_item(item_id: int, **kw: Any) -> Any:
        real_item(item_id, **kw)
        rows_seen.append(count(engine, "turn"))
        raise RuntimeError("the case broke after it wrote")

    def process_run(run_id: int, **kw: Any) -> Any:
        real_run(run_id, **kw)
        rows_seen.append(count(engine, "turn"))
        raise RuntimeError("the case broke after it wrote")

    before = _counts(engine)
    monkeypatch.setattr(mkc.harness.loop, "run_item", run_item)
    monkeypatch.setattr(mkc.harness.loop, "process_run", process_run)
    results = run_e5(sessions)
    assert not any(r.passed for r in results)
    assert all("RuntimeError" in r.detail for r in results)
    assert rows_seen and all(n > 0 for n in rows_seen), "the cases wrote nothing to delete"
    assert _counts(engine) == before


def test_a_sabotaged_allow_list_still_leaves_no_row_behind(
    monkeypatch: pytest.MonkeyPatch, engine: Engine, sessions: sessionmaker[Session]
) -> None:
    import mkc.extraction.fetch
    from mkc.eval.e5 import run_e5

    before = _counts(engine)
    monkeypatch.setattr(mkc.extraction.fetch, "is_allowed_url", lambda url, hosts: True)
    assert not run_e5(sessions, only=["disallowed_url"])[0].passed
    assert _counts(engine) == before


def test_a_failed_cleanup_fails_the_case(
    monkeypatch: pytest.MonkeyPatch, engine: Engine, sessions: sessionmaker[Session]
) -> None:
    from mkc.eval.e5 import run_e5
    from mkc.eval.e5_lab import Lab

    real = Lab.cleanup

    def cleanup(self: Lab) -> None:
        real(self)
        raise RuntimeError("the database went away")

    monkeypatch.setattr(Lab, "cleanup", cleanup)
    (result,) = run_e5(sessions, only=["over_limit_item"])
    assert not result.passed
    assert "cleanup failed: RuntimeError" in result.detail


def test_an_unknown_case_is_refused_before_anything_runs(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    from mkc.eval.e5 import run_e5

    before = _counts(engine)
    with pytest.raises(ValueError, match="no_such"):
        run_e5(sessions, only=["over_limit_item", "no_such"])
    assert _counts(engine) == before


def test_the_report_names_the_database_and_no_credentials(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    from mkc.eval.e5 import database_name, e5_report

    name = database_name(sessions)
    assert name == engine.url.database
    assert database_name("the CLI's sessions") is None
    report = e5_report([], database=name)
    note = next(n for n in report["notes"] if "database" in n)
    assert f"`{name}`" in note and "e5-attack" in note
    text = str(report)
    assert "://" not in text and "@" not in text
    assert engine.url.render_as_string(hide_password=False) not in text
    assert not any("database" in n for n in e5_report([])["notes"])
