"""MKC-457 mutation pass, item 1 (lane A test agent, wave 12; decision 174).

Mutant M7 (`resume_run` calling `claim_run` without `run_id`) survived: with an older
claimable run in the table, the lease went to that run, not to the one being resumed.
"""

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from mkc.harness.start import resume_run
from tests.harness.conftest import engine, make_run
from tests.test_cli_resume_lease import _row

__all__ = ["engine"]


def test_the_lease_goes_to_the_resumed_run_not_an_older_claimable_one(engine: Engine) -> None:
    older, _ = make_run(engine, "queued", run_state="running")  # free lease, lower id
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    with Session(engine) as session, session.begin():
        resume_run(session, run_id, lease_owner="cli-me", lease_seconds=60)
    assert _row(engine, run_id)[:3] == ("running", None, "cli-me")
    assert _row(engine, older)[2:] == (None, None), "another run got the lease"
