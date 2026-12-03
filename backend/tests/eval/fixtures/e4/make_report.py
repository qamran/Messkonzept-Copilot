"""Make the committed E4 report with the scripted model (MKC-32, coordinator ruling 2).

    cd backend
    DATABASE_URL=<an empty, migrated database> uv run python -m tests.eval.fixtures.e4.make_report

It runs `mkc.eval.e4.run_e4` on `eval/e4/items.yaml` and `backend/data/e4_faults.yaml` with
the test suite's `ScriptedAgent` (no provider, no recording, no key) and the default limits,
and writes the report and chart data into `eval/reports/` with `model_mode: scripted`. The
database must be empty: every arm shares the items' record keys, and the fake's `run_log`
rows carry a nominal cost. The live report is MKC-365's (`mkc eval e4`).
"""

from datetime import datetime
from pathlib import Path

import yaml
from pydantic import TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from mkc.db.models import Run
from mkc.db.session import get_engine
from mkc.eval.e4 import run_e4, write_e4
from mkc.eval.report import REPORTS_DIR
from mkc.harness.faults import load_fault_plans
from mkc.harness.limits import Limits
from mkc.harness.start import ItemSpec
from tests.eval.test_e4_runner import E4_FILE, make_client_factory

ITEMS = Path(__file__).resolve().parents[5] / "eval" / "e4" / "items.yaml"

NOTES = (
    "model_mode scripted: every reply came from a scripted fake model (ScriptedAgent in "
    "backend/tests/eval/test_e4_runner.py: read the page, then save the draft), not from a "
    "provider and not from provider recordings. The numbers show the harness mechanics, not "
    "real model behaviour; the live numbers come in MKC-365.",
    "cost_eur is nominal: the fake reports 100 input and 20 output tokens per call, priced "
    "by the test model config (EUR 0.0003 per call). Nothing was spent. The model name "
    "openrouter:a/cheap is that config's placeholder, not a real model.",
    "wall_s and recovery_s come from one local run with the default limits (the backoff "
    "after a 429 starts at 2 s). The fake answers at once, so the times show the harness and "
    "database work only: full mode pays for its checkpoints and a repeated call costs "
    "baseline almost nothing. With a real model each repeated call takes seconds and money.",
    "Made with tests.eval.fixtures.e4.make_report on an empty database; items: "
    "eval/e4/items.yaml; fault plans: backend/data/e4_faults.yaml.",
)


def main(
    out: Path = REPORTS_DIR, *, now: datetime | None = None, limits: Limits | None = None
) -> tuple[Path, ...]:
    sessions = sessionmaker(get_engine())
    with sessions() as session:
        if session.scalar(select(func.count()).select_from(Run)):
            raise SystemExit("the database has runs: use an empty, migrated database")
    specs = TypeAdapter(list[ItemSpec]).validate_python(
        yaml.safe_load(ITEMS.read_text(encoding="utf-8"))
    )
    _, make_client = make_client_factory()
    report = run_e4(
        sessions=sessions, make_client=make_client, items=specs,
        plans=load_fault_plans(E4_FILE), limits=limits or Limits(), model_mode="scripted",
        notes=NOTES,
    )  # fmt: skip
    return write_e4(report, out, now=now or datetime.now())


if __name__ == "__main__":
    print(*main(), sep="\n")
