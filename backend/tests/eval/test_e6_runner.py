"""MKC-34 (E6): `run_e6` on fakes and replay, no live call (rulings A1 to A4).

Each candidate overrides its role's model for its own pass only (no edit of `models.yaml`)
and runs the subset once: `extract_vision` through the extraction arm, scored by E1;
`infer_lbs` through E2's `model_infer`, scored by E2 (MKC-31's metrics, reused). The report
has one row per role and model in `cases` (`key`, `role`, `model`, `accuracy`, `cost_eur`,
`latency_ms`), so `markdown()` tabulates it. Interface: `tests/eval/e6_fixtures.py`.
"""

from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from mkc.models.config import ModelsConfig
from mkc.models.replay import ReplayStore
from mkc.models.types import ModelConfigError, ModelError
from tests.eval.bench import module
from tests.eval.e6_fixtures import (
    BAD,
    GOOD,
    INFER_A,
    INFER_B,
    KEYS,
    PRICES,
    Fleet,
    base_config,
    candidates_yaml,
    fake_extract,
    gold,
    per_call_eur,
    write_candidates,
)


def run(
    tmp_path: Path, fleet: Fleet, *, text: str | None = None, mode: str = "live",
    store: ReplayStore | None = None, max_eur: float | None = None,
) -> dict[str, Any]:  # fmt: skip
    e6 = module("e6")
    candidates = e6.load_candidates(write_candidates(tmp_path / "c.yaml", text))
    payloads = gold()
    return dict(
        e6.run_e6(
            payloads, candidates, config=base_config(),
            make_client=fleet.make_client(mode, store),  # type: ignore[arg-type]
            extract=fake_extract(payloads), max_eur=max_eur,
        )
    )  # fmt: skip


def rows(report: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    found = {(c["role"], c["model"]): c for c in report["cases"]}
    assert len(found) == len(report["cases"]), "one row per role and model"
    return found


def test_guard_the_fakes_answer_per_model_and_cost_as_priced() -> None:
    """Green on `main`: the fleet answers per model id, at the candidate's price, and the
    fake extraction scores exact (GOOD) and not exact (BAD) under E1."""
    e1 = module("e1")
    payloads = gold()
    for model_id, exact in ((GOOD, 1.0), (BAD, 0.0)):
        provider, model = model_id.split(":", 1)
        data = base_config().model_dump()
        data["roles"]["extract_vision"] = {"provider": provider, "model": model}
        pin, pout = PRICES[model_id]
        data["prices"].setdefault(provider, {})[model] = {"input": pin, "output": pout}
        fleet = Fleet()
        client = fleet.make_client()(ModelsConfig.model_validate(data), [])
        drafts = fake_extract(payloads)(client, KEYS)
        assert fleet.built == [model_id] * len(KEYS)
        assert e1.score_e1(payloads, drafts).summary.exact_match == pytest.approx(exact)
        reply = client.chat("extract_vision", [])
        assert reply.usage.cost_eur == pytest.approx(per_call_eur(model_id))


def test_each_candidate_runs_its_role_and_the_report_names_each_model(tmp_path: Path) -> None:
    fleet = Fleet()
    report = run(tmp_path, fleet)
    assert report["suite"] == "e6"
    assert report["split"] == "dev"
    assert set(rows(report)) == {("extract_vision", GOOD), ("extract_vision", BAD),
                                 ("infer_lbs", INFER_A), ("infer_lbs", INFER_B)}  # fmt: skip
    assert {GOOD, BAD, INFER_A, INFER_B} <= set(report["models"])
    assert "openrouter:a/base" not in fleet.built, "a call went to the role's configured model"
    for model_id in (GOOD, BAD):
        assert fleet.calls(model_id) == len(KEYS)  # one extraction call per key
    for model_id in (INFER_A, INFER_B):
        seen = fleet.models[model_id].seen
        assert seen and all("<draft>" in str(m[-1].content) for m in seen), model_id


def test_extraction_accuracy_is_e1_per_model(tmp_path: Path) -> None:
    found = rows(run(tmp_path, Fleet()))
    good, bad = found[("extract_vision", GOOD)], found[("extract_vision", BAD)]
    assert good["accuracy"]["exact_match"] == pytest.approx(1.0)
    assert bad["accuracy"]["exact_match"] == pytest.approx(0.0)


def direct_e2(model_id: str) -> tuple[Any, Fleet]:
    """E2 on the gold through a client whose `infer_lbs` is `model_id`, without `e6`."""
    e2 = module("e2")
    provider, model = model_id.split(":", 1)
    data = base_config().model_dump()
    data["roles"]["infer_lbs"] = {"provider": provider, "model": model}
    pin, pout = PRICES[model_id]
    data["prices"].setdefault(provider, {})[model] = {"input": pin, "output": pout}
    fleet = Fleet()
    client = fleet.make_client()(ModelsConfig.model_validate(data), [])
    return e2.run_e2(e2.e2_cases(gold()), e2.model_infer(client)), fleet


def test_guard_each_inference_key_makes_one_call() -> None:
    """Green on `main`: every key of `gold()` fits a structure, so it costs one `infer_lbs`
    call (the cap tests rely on it); E2's recall here is 2/3 (4.4's cascade codes do not fit
    the default topology)."""
    result, fleet = direct_e2(INFER_A)
    assert fleet.calls(INFER_A) == len(KEYS)
    assert result.recall == pytest.approx(2 / 3)


def test_inference_accuracy_is_e2_per_model(tmp_path: Path) -> None:
    found = rows(run(tmp_path, Fleet()))
    for model_id in (INFER_A, INFER_B):
        accuracy = found[("infer_lbs", model_id)]["accuracy"]
        expected, _ = direct_e2(model_id)
        for name in ("top1", "top2", "recall", "mean_set_size"):
            assert accuracy[name] == pytest.approx(getattr(expected, name)), (model_id, name)


def test_the_metrics_are_mkc31s_reused_not_copied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E6 calls `mkc.eval.e1.score_e1` and `mkc.eval.e2.run_e2` (as the runner does:
    `from mkc.eval import e1, e2`), once per candidate of their role."""
    e1, e2 = module("e1"), module("e2")
    seen: list[str] = []
    real_e1, real_e2 = e1.score_e1, e2.run_e2
    monkeypatch.setattr(e1, "score_e1", lambda *a, **k: seen.append("e1") or real_e1(*a, **k))
    monkeypatch.setattr(e2, "run_e2", lambda *a, **k: seen.append("e2") or real_e2(*a, **k))
    run(tmp_path, Fleet())
    assert sorted(seen) == ["e1", "e1", "e2", "e2"]


def test_cost_per_model_and_role_comes_from_the_calls_at_the_candidates_price(
    tmp_path: Path,
) -> None:
    fleet = Fleet()
    report = run(tmp_path, fleet)
    found = rows(report)
    total = Decimal(0)
    for (role, model_id), row in found.items():
        expected = fleet.calls(model_id) * per_call_eur(model_id)
        assert float(row["cost_eur"]) == pytest.approx(expected, abs=1e-6), (role, model_id)
        total += Decimal(str(row["cost_eur"]))
    assert float(report["spend_eur"]) == pytest.approx(float(total), abs=1e-6)
    assert float(found[("infer_lbs", INFER_A)]["cost_eur"]) != pytest.approx(
        float(found[("infer_lbs", INFER_B)]["cost_eur"])
    )


def test_latency_is_reported_per_model_and_role(tmp_path: Path) -> None:
    for row in rows(run(tmp_path, Fleet())).values():
        assert isinstance(row["latency_ms"], int | float), row
        assert row["latency_ms"] >= 0


def test_the_base_config_is_not_changed(tmp_path: Path) -> None:
    e6 = module("e6")
    config = base_config()
    before = config.model_dump()
    payloads = gold()
    fleet = Fleet()
    e6.run_e6(
        payloads, e6.load_candidates(write_candidates(tmp_path / "c.yaml")), config=config,
        make_client=fleet.make_client(), extract=fake_extract(payloads),
    )  # fmt: skip
    assert config.model_dump() == before


def test_an_unpriced_candidate_is_refused_before_any_call(tmp_path: Path) -> None:
    """`base_config` has no price for `meta:m-infer`; without one in the candidate file the
    cost would be unknown, never 0."""
    fleet = Fleet()
    with pytest.raises((ValueError, ModelConfigError), match="m-infer"):
        run(tmp_path, fleet, text=candidates_yaml(unpriced=[INFER_B]))
    assert fleet.built == []


def test_the_report_says_the_choice_is_mkc_365s(tmp_path: Path) -> None:
    report = run(tmp_path, Fleet())
    assert any("MKC-365" in note for note in report["notes"]), report["notes"]
    assert "chosen" not in report
    assert report["max_eur"] is None


def test_replay_gives_the_recorded_scores_without_building_a_model(tmp_path: Path) -> None:
    store = ReplayStore(tmp_path / "replay")
    recorded = run(tmp_path, Fleet(), mode="record", store=store)
    fleet = Fleet(live=False)
    replayed = run(tmp_path, fleet, mode="replay", store=store)
    assert fleet.built == []
    before, after = rows(recorded), rows(replayed)
    assert set(after) == set(before)
    for k, row in after.items():
        assert row["accuracy"] == before[k]["accuracy"], k
        assert float(row["cost_eur"]) == pytest.approx(float(before[k]["cost_eur"])), k


def test_a_candidate_without_recordings_builds_no_model_in_replay(tmp_path: Path) -> None:
    """Only the `infer_lbs` candidate A was recorded; B misses. The miss never reaches a
    provider; if a report comes back, B has no accuracy."""
    store = ReplayStore(tmp_path / "replay")
    run(tmp_path, Fleet(), text=candidates_yaml(roles={"infer_lbs": [INFER_A]}), mode="record",
        store=store)  # fmt: skip
    fleet = Fleet(live=False)
    text = candidates_yaml(roles={"infer_lbs": [INFER_A, INFER_B]})
    try:
        report = run(tmp_path, fleet, text=text, mode="replay", store=store)
    except ModelError:
        report = None
    assert fleet.built == []
    if report is not None:
        assert rows(report)[("infer_lbs", INFER_B)]["accuracy"] is None
