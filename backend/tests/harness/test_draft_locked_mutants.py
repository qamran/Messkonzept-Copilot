"""MKC-25 mutation pass (survivor D8): the queue row that can lock a key is the key's own.

An approved item queued for another concept's draft must not lock this concept.
"""

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from mkc.db.models import Approval
from mkc.harness.tools import ToolEnv
from tests.extraction.drafts import valid_draft
from tests.harness.conftest import make_run
from tests.harness.test_approvals import bodies, env_for, save, set_state


@pytest.fixture(autouse=True)
def empty_queue(engine: Engine) -> Iterator[None]:
    with engine.begin() as conn:
        conn.execute(text("truncate approval restart identity cascade"))
    yield


def test_an_approved_queue_row_of_another_key_does_not_lock(engine: Engine) -> None:
    run_id, (_, other) = make_run(engine, "running", "running")  # MK-1, MK-2
    result = save(engine, ToolEnv(run_id, other, "sha256:doc", "MK-2"), valid_draft("other"))
    assert result.ok, result.error
    with Session(engine) as session, session.begin():
        session.add(Approval(draft_id=result.data["draft_id"], item_id=other))
    set_state(engine, other, "approved")
    second_run, (c,) = make_run(engine, "running")  # MK-1, no draft yet
    mine = save(engine, env_for(second_run, c), valid_draft("mine"))
    assert mine.ok, mine.error
    assert sorted(b["title"] for b in bodies(engine)) == ["mine", "other"]
