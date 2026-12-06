"""MKC-34 (E6): the `--max-eur` cost cap stops the run before it would pass the cap
(success criterion 2, ruling A2).

Every call here costs the same, EUR 0.00012 (1 input and 1 output token at USD 100 and
20 per million, 1 EUR = 1 USD). With a cap of EUR 0.0003 two calls fit and a third would
pass it. An E4-style check ("start nothing once the spend has reached the cap") would make
the third call and end at EUR 0.00036, so these tests tell the two apart. How the next
call's cost is foreseen is the development agent's choice; only the outcome is pinned:
the spend never passes the cap, a candidate cut short or never started has no accuracy and
is named in `not_run`, and the report names the cap.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.eval.bench import module
from tests.eval.e6_fixtures import Fleet, base_config, fake_extract, gold, write_candidates

PER_CALL = 0.00012
CAP = 0.0003
ONE, TWO, READER = "openrouter:x/cap-one", "openrouter:x/cap-two", "openrouter:x/cap-reader"


def uniform(roles: dict[str, list[str]]) -> str:
    def entry(model_id: str) -> dict[str, Any]:
        provider, model = model_id.split(":", 1)
        return {"provider": provider, "model": model, "price": {"input": 100.0, "output": 20.0}}

    data = {"split": "dev", "keys": list(gold()),
            "roles": {r: [entry(m) for m in ms] for r, ms in roles.items()}}  # fmt: skip
    return yaml.safe_dump(data, sort_keys=False)


def run(tmp_path: Path, fleet: Fleet, roles: dict[str, list[str]], max_eur: float | None) -> Any:
    e6 = module("e6")
    candidates = e6.load_candidates(write_candidates(tmp_path / "c.yaml", uniform(roles)))
    payloads = gold()
    return e6.run_e6(
        payloads, candidates, config=base_config(), make_client=fleet.make_client(),
        extract=fake_extract(payloads), max_eur=max_eur,
    )  # fmt: skip


def by_model(report: Any) -> dict[str, dict[str, Any]]:
    return {c["model"]: c for c in report["cases"]}


def test_guard_without_a_cap_every_candidate_runs_to_the_end(tmp_path: Path) -> None:
    fleet = Fleet()
    report = run(tmp_path, fleet, {"infer_lbs": [ONE, TWO]}, None)
    assert fleet.total_calls() >= 3  # so a cap of two calls cuts the run
    assert float(report["spend_eur"]) == pytest.approx(fleet.total_calls() * PER_CALL)
    assert not report.get("not_run")
    assert all(row["accuracy"] is not None for row in report["cases"])


def test_the_run_stops_before_a_call_would_pass_the_cap(tmp_path: Path) -> None:
    fleet = Fleet()
    report = run(tmp_path, fleet, {"infer_lbs": [ONE, TWO]}, CAP)
    assert fleet.total_calls() * PER_CALL <= CAP + 1e-12, fleet.total_calls()
    assert float(report["spend_eur"]) <= CAP + 1e-12
    assert report["max_eur"] == CAP
    assert any(str(CAP) in note for note in report["notes"]), report["notes"]


def test_a_candidate_cut_short_or_not_started_has_no_accuracy(tmp_path: Path) -> None:
    report = run(tmp_path, Fleet(), {"infer_lbs": [ONE, TWO]}, CAP)
    rows = by_model(report)
    assert set(rows) == {ONE, TWO}  # every candidate keeps its row
    for model_id in (ONE, TWO):
        assert rows[model_id]["accuracy"] is None, model_id
    assert set(report["not_run"]) == {rows[ONE]["key"], rows[TWO]["key"]}


def test_the_cap_counts_every_role(tmp_path: Path) -> None:
    """Three extraction calls (EUR 0.00036) pass a cap of EUR 0.0003: the extraction
    candidate is cut and the inference candidate never starts."""
    fleet = Fleet()
    report = run(tmp_path, fleet, {"extract_vision": [READER], "infer_lbs": [ONE]}, CAP)
    assert fleet.total_calls() * PER_CALL <= CAP + 1e-12
    assert fleet.calls(ONE) == 0
    rows = by_model(report)
    assert rows[READER]["accuracy"] is None and rows[ONE]["accuracy"] is None
    assert set(report["not_run"]) == {rows[READER]["key"], rows[ONE]["key"]}


@pytest.mark.parametrize("cap", [0.0, -1.0])
def test_a_cap_of_zero_or_less_is_refused(tmp_path: Path, cap: float) -> None:
    fleet = Fleet()
    with pytest.raises(ValueError, match="max_eur"):
        run(tmp_path, fleet, {"infer_lbs": [ONE]}, cap)
    assert fleet.built == []
