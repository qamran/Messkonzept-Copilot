"""MKC-595.15 (issue #610), success criteria 1 and 3: `GET /api/operators` tells a signed-in
user every supported operator, where its Messkonzepte come from, whether a segmenter exists,
how many approved records the catalogue holds and the latest fetched document and run.

Pinned interface (test agent):

- `GET /api/operators`, any signed-in user (`require_user`: 401 without a token; no admin role
  needed). Read only: GET only, no write (not even the `operator` upsert a fetch does), no
  fetch, no model call.
- The answer is a JSON array, one entry per operator of `operators.yaml`
  (`mkc.extraction.operators.operators_path()`, so `MKC_OPERATORS_FILE` applies), in file
  order. An operator that only the catalogue names (not in the file) has no entry.
- Each entry has these keys:
  - `id`, `name`, `voltage_level`: as in the file;
  - `source_url`: the file's `url` (where the operator publishes the PDF);
  - `allowed_hosts`: the file's `allowed_hosts`, as a list (lower case, as the loader keeps
    them);
  - `edition` (str), `pages` (int), `concepts` (int), `checked_by` (str), `note` (str): the
    edition facts, moved from the YAML comments into fields of `operators.yaml` (same names
    there). All optional in the file (an older file without them still loads, and the
    loader's existing consumers keep working); a missing one is null. `edition` is the
    printed edition text (e.g. "Ausgabe September 2026"), never the integer edition counter
    of the `operator` / `source_document` tables;
  - `segmenter` (bool): the id is a key of `mkc.extraction.segment.SEGMENTERS`;
  - `records` (int): the committed `messkonzept` rows whose body's `operator` is the id;
  - `latest_document`: {`document_hash`, `fetched_at`} of the operator's `source_document`
    with the highest `edition` (`document_hash` is its `sha256`; `fetched_at` ISO 8601), or
    null when none was fetched;
  - `last_run`: {`id`, `state`, `started_at`} of the newest run (highest id) with an item
    whose `task.operator_id` is the id (as `GET /api/runs` names a run's operator), or null.
    `started_at` is ISO 8601 or null.
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from mkc.extraction.operators import load_operators
from mkc.extraction.segment import SEGMENTERS
from tests.advisor.test_rules_api import admin, user
from tests.operators_api.helpers import (
    BERLIN,
    MUSTER,
    NEW_NETZ,
    ROUTE,
    SACHSEN,
    api,
    document,
    engine,
    entries,
    entry,
    parse,
    records,
    run,
    sessions,
    yaml_entries,
)

__all__ = ["api", "engine", "sessions"]

KEYS = {
    "id",
    "name",
    "voltage_level",
    "source_url",
    "allowed_hosts",
    "edition",
    "pages",
    "concepts",
    "checked_by",
    "note",
    "segmenter",
    "records",
    "latest_document",
    "last_run",
}
FACTS = ("edition", "pages", "concepts", "checked_by", "note")


# --- access -----------------------------------------------------------------------------------


def test_without_a_token_the_route_is_401(api: TestClient) -> None:
    assert api.get(ROUTE).status_code == 401


def test_a_signed_in_user_without_the_admin_role_reads_it(api: TestClient) -> None:
    assert api.get(ROUTE, headers=user()).status_code == 200


def test_an_admin_reads_it_too(api: TestClient) -> None:
    assert api.get(ROUTE, headers=admin()).status_code == 200


# --- the operators of the file ----------------------------------------------------------------


def test_one_entry_per_operator_of_the_file_in_file_order(api: TestClient) -> None:
    assert [e["id"] for e in entries(api, user())] == [e["id"] for e in yaml_entries()]


def test_every_entry_carries_the_pinned_keys(api: TestClient) -> None:
    for found in entries(api, user()):
        assert set(found) >= KEYS, f"{found.get('id')}: missing {KEYS - set(found)}"


def test_name_level_source_url_and_hosts_come_from_the_file(api: TestClient) -> None:
    by_id = {e["id"]: e for e in entries(api, user())}
    for written in yaml_entries():
        found = by_id[written["id"]]
        assert found["name"] == written["name"]
        assert found["voltage_level"] == written["voltage_level"]
        assert found["source_url"] == written["url"]
        assert found["allowed_hosts"] == [str(h).lower() for h in written["allowed_hosts"]]


def test_the_edition_facts_are_fields_of_the_file_now() -> None:
    """The YAML comments' facts (decisions 74 and 231) are fields of `operators.yaml`."""
    by_id = {e["id"]: e for e in yaml_entries()}
    assert by_id[BERLIN]["pages"] == 33
    assert "2026" in str(by_id[BERLIN]["edition"])
    assert by_id[SACHSEN]["pages"] == 9
    assert by_id[SACHSEN]["concepts"] == 11
    assert "2025" in str(by_id[SACHSEN]["edition"])
    assert "MKC-27" in str(by_id[SACHSEN]["checked_by"])
    assert by_id[NEW_NETZ]["pages"] == 11
    assert "10.09.2025" in str(by_id[NEW_NETZ]["edition"])
    assert "MKC-56" in str(by_id[NEW_NETZ]["checked_by"])


def test_the_api_serves_the_files_edition_facts(api: TestClient) -> None:
    by_id = {e["id"]: e for e in entries(api, user())}
    for written in yaml_entries():
        for fact in FACTS:
            assert by_id[written["id"]][fact] == written.get(fact), f"{written['id']}.{fact}"
    assert by_id[BERLIN]["pages"] == 33


def test_the_loaders_existing_consumers_keep_working() -> None:
    """`load_operators()` still reads the repo file with the five original fields."""
    ops = load_operators()
    assert list(ops) == [e["id"] for e in yaml_entries()]
    for written in yaml_entries():
        op = ops[written["id"]]
        assert (op.id, op.name, op.voltage_level, op.url) == (
            written["id"],
            written["name"],
            written["voltage_level"],
            written["url"],
        )
        assert op.allowed_hosts == tuple(str(h).lower() for h in written["allowed_hosts"])


def test_every_operator_of_the_repo_file_has_a_segmenter(api: TestClient) -> None:
    for found in entries(api, user()):
        assert found["segmenter"] is (found["id"] in SEGMENTERS)
        assert found["segmenter"] is True


# --- another operators file -------------------------------------------------------------------

MUSTER_FILE = """\
operators:
  - id: musterstadt-netz
    name: Stadtwerke Musterstadt Netz GmbH
    voltage_level: NS
    url: https://www.musterstadt.example/messkonzepte.pdf
    allowed_hosts: [WWW.Musterstadt.example]
"""


@pytest.fixture
def muster_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A fictional operator without a segmenter and without edition facts."""
    path = tmp_path / "operators.yaml"
    path.write_text(MUSTER_FILE, encoding="utf-8")
    monkeypatch.setenv("MKC_OPERATORS_FILE", str(path))
    return path


def test_the_route_reads_the_configured_file(muster_file: Path, api: TestClient) -> None:
    found = entries(api, user())
    assert [e["id"] for e in found] == [MUSTER]
    only = found[0]
    assert only["segmenter"] is False
    assert only["allowed_hosts"] == ["www.musterstadt.example"]
    assert only["source_url"] == "https://www.musterstadt.example/messkonzepte.pdf"
    for fact in FACTS:
        assert only[fact] is None, fact
    assert only["records"] == 0
    assert only["latest_document"] is None
    assert only["last_run"] is None


# --- what the database holds ------------------------------------------------------------------


def test_records_count_the_approved_catalogue_rows_per_operator(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    records(sessions, BERLIN, 2)
    records(sessions, SACHSEN, 1)
    records(sessions, MUSTER, 3)  # an operator only the catalogue names
    found = entries(api, user())
    by_id = {e["id"]: e for e in found}
    assert by_id[BERLIN]["records"] == 2
    assert by_id[SACHSEN]["records"] == 1
    assert by_id[NEW_NETZ]["records"] == 0
    assert MUSTER not in by_id


def test_without_a_fetch_or_a_run_both_are_null(api: TestClient) -> None:
    for found in entries(api, user()):
        assert found["records"] == 0
        assert found["latest_document"] is None
        assert found["last_run"] is None


def test_the_latest_document_is_the_highest_edition(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    first = datetime(2026, 11, 27, 10, 0, tzinfo=UTC)
    second = datetime(2026, 12, 3, 14, 30, tzinfo=UTC)
    document(sessions, BERLIN, 1, "a" * 64, first)
    document(sessions, BERLIN, 2, "c" * 64, second)
    document(sessions, SACHSEN, 1, "5" * 64, first)
    berlin = entry(api, user(), BERLIN)
    assert berlin["latest_document"]["document_hash"] == "c" * 64
    assert parse(berlin["latest_document"]["fetched_at"]) == second
    assert entry(api, user(), SACHSEN)["latest_document"]["document_hash"] == "5" * 64
    assert entry(api, user(), NEW_NETZ)["latest_document"] is None


def test_the_edition_stays_the_files_text_whatever_the_edition_counter(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    document(sessions, BERLIN, 2, "c" * 64, datetime(2026, 12, 3, tzinfo=UTC))
    written = next(e for e in yaml_entries() if e["id"] == BERLIN)
    assert entry(api, user(), BERLIN)["edition"] == written["edition"]


def test_the_last_run_is_the_newest_run_of_the_operator(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    started = datetime(2026, 12, 5, 8, 15, tzinfo=UTC)
    run(sessions, BERLIN, "done", datetime(2026, 12, 1, 9, 0, tzinfo=UTC))
    sachsen = run(sessions, SACHSEN, "done", datetime(2026, 12, 2, 9, 0, tzinfo=UTC))
    newest = run(sessions, BERLIN, "stopped", started)
    berlin = entry(api, user(), BERLIN)["last_run"]
    assert berlin["id"] == newest
    assert berlin["state"] == "stopped"
    assert parse(berlin["started_at"]) == started
    assert entry(api, user(), SACHSEN)["last_run"]["id"] == sachsen
    assert entry(api, user(), NEW_NETZ)["last_run"] is None


def test_a_run_not_started_yet_has_a_null_start(
    api: TestClient, sessions: sessionmaker[Session]
) -> None:
    queued = run(sessions, NEW_NETZ, "running", None)
    last = entry(api, user(), NEW_NETZ)["last_run"]
    assert last == {"id": queued, "state": "running", "started_at": None}


# --- read only --------------------------------------------------------------------------------


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_the_route_takes_no_write(api: TestClient, method: str) -> None:
    response = api.request(method.upper(), ROUTE, headers=admin(), json={})
    assert response.status_code == 405


def test_reading_writes_nothing(api: TestClient, engine: Engine) -> None:
    """Not even the `operator` upsert a fetch does: the GET leaves every table as it was."""

    def counts() -> tuple[int, ...]:
        with engine.connect() as conn:
            return tuple(
                conn.execute(text(f"select count(*) from {table}")).scalar_one()
                for table in ("operator", "source_document", "run", "item", "messkonzept")
            )

    before = counts()
    entries(api, user())
    entries(api, admin())
    assert counts() == before == (0, 0, 0, 0, 0)
