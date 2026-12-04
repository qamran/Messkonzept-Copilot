"""MKC-457 item 6: the gap test for mutant M13 (lane A, wave 12; PR #456 review note 6,
coordinator ruling 7).

M13 drops the `kind == "model"` filter from `mkc.harness.runner.earlier_cost`. It survived the
relevant tests: the run_log tracer writes `mode` and `cost_eur` only on model rows, so no
test had a costed row of another kind. The filter is the contract (only model calls are
billed), so a non-model row with a mode and a cost must not count. Green on the real code,
red on the mutant.
"""

from decimal import Decimal

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from mkc.db.models import RunLog
from tests.harness.test_baseline import go, make, saved
from tests.harness.test_baseline_cost_attempts import LIMIT, _stop_reason
from tests.models.fakes import FakeChatModel


def test_only_model_rows_of_earlier_attempts_count(engine: Engine) -> None:
    run_id, _ = make(engine, 2)
    with Session(engine) as session, session.begin():
        session.add(RunLog(run_id=run_id, item_id=None, step=1, kind="tool", name="read_diagram",
                           ok=True, mode="live", cost_eur=Decimal("0.0006")))  # fmt: skip
    model = FakeChatModel(responses=[saved(1), saved(2)])
    go(engine, run_id, model, limits=LIMIT)
    assert len(model.seen) == 2 and _stop_reason(engine, run_id) is None
