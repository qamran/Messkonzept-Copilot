"""MKC-37 mutation pass (test agent): `mkc advisor rules` cases no earlier test pinned.

- `sync` refuses a drafted row with a derived row's id, and writes nothing;
- `draft_rows` stops once the spend reaches the limit exactly, and counts the cost of a call
  that found no prose condition;
- `prose_candidates` takes a concept whose only sign is an `sVE` meter;
- `draft` exits 1 when it stopped at the limit, 2 for a key outside the catalogue (even next
  to a known one) and when no concept is left to draft; a rerun replaces the concept's row.
"""

from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from mkc.advisor.cli import draft_rows, prose_candidates, write_rules_file
from mkc.advisor.rules import load_rules, load_rules_file
from mkc.cli import app
from tests.advisor.scenarios import C1, C4, C5, HINTERSCHALTUNG, concept, meter
from tests.advisor.test_drafting import AGREE, PAGE, PAGE_TEXT, client, drafted
from tests.advisor.test_rules_cli import DIGEST, RUNNER, _store, c4_prose, fakes
from tests.advisor.test_rules_db import add_catalogue, sessions

__all__ = ["fakes", "sessions"]

OPERATOR_ARGS = ["advisor", "rules", "draft", "--operator", "musterstadt-netz"]


def test_sync_refuses_a_drafted_row_with_a_derived_id(
    sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    add_catalogue(sessions)
    rules_file = tmp_path / "rules.yaml"
    write_rules_file(rules_file, [c4_prose().model_copy(update={"id": "musterstadt-netz-4"})])

    result = RUNNER.invoke(app, ["advisor", "rules", "sync", "--file", str(rules_file)])

    assert result.exit_code == 2
    with sessions() as session:
        assert load_rules(session) == []


def test_draft_rows_stops_when_the_spend_reaches_the_limit() -> None:
    first = draft_rows([C4], lambda _c: {PAGE: PAGE_TEXT}, client(drafted(), AGREE)[0], 1.0)

    run = draft_rows(
        [C4, C5], lambda _c: {PAGE: PAGE_TEXT}, client(drafted(), AGREE)[0], first.total_eur
    )

    assert run.stopped is True
    assert [r.concept_key for r in run.rules] == [C4.concept_key]


def test_draft_rows_counts_a_call_without_prose() -> None:
    repeated = client(drafted(when={"battery": True}), AGREE)[0]  # C4's derived row has it

    run = draft_rows([C4], lambda _c: {PAGE: PAGE_TEXT}, repeated, 1.0)

    assert run.rules == []
    assert run.total_eur > 0
    assert "no prose condition" in run.lines[0]


def test_an_sve_meter_alone_makes_a_prose_candidate() -> None:
    z1 = meter("Z1", "Bezug", ["Bezug"])
    zsv = meter("Zsv", "sVE", ["Bezug"], upstream="Z1")
    only_meter = concept(701, "9", "Nur Zähler", [z1, zsv], [], [(HINTERSCHALTUNG, "stated")])

    assert prose_candidates([C1, only_meter]) == [only_meter]


def test_draft_exits_1_when_it_stops_at_the_limit(
    sessions: sessionmaker[Session], tmp_path: Path, fakes: list[list[int]]
) -> None:
    _store(sessions, C4, DIGEST)
    _store(sessions, C5, DIGEST)

    result = RUNNER.invoke(
        app, [*OPERATOR_ARGS, "--max-eur", "1e-12", "--out", str(tmp_path / "rules.yaml")]
    )

    assert result.exit_code == 1, result.output
    assert "stopped: spend" in result.output


def test_draft_refuses_an_unknown_key_next_to_a_known_one(
    sessions: sessionmaker[Session], tmp_path: Path, fakes: list[list[int]]
) -> None:
    _store(sessions, C4, DIGEST)
    out = tmp_path / "rules.yaml"
    keys = ["--key", C4.concept_key, "--key", "musterstadt-netz:99"]

    result = RUNNER.invoke(app, [*OPERATOR_ARGS, *keys, "--out", str(out)])

    assert result.exit_code == 2
    assert not out.exists()


def test_draft_with_nothing_to_draft_exits_2(
    sessions: sessionmaker[Session], tmp_path: Path, fakes: list[list[int]]
) -> None:
    _store(sessions, C1, DIGEST)  # no PV, no battery, no controllable consumer
    out = tmp_path / "rules.yaml"

    result = RUNNER.invoke(app, [*OPERATOR_ARGS, "--out", str(out)])

    assert result.exit_code == 2
    assert not out.exists()


def test_a_rerun_replaces_the_concepts_row(
    sessions: sessionmaker[Session], tmp_path: Path, fakes: list[list[int]]
) -> None:
    _store(sessions, C4, DIGEST)
    out = tmp_path / "rules.yaml"
    write_rules_file(out, [c4_prose("needs_review")])

    result = RUNNER.invoke(app, [*OPERATOR_ARGS, "--out", str(out)])

    assert result.exit_code == 0, result.output
    assert [(r.id, r.status) for r in load_rules_file(out)] == [
        ("musterstadt-netz-4-prose", "machine_verified")
    ]
