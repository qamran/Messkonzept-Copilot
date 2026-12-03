"""MKC-48 mutation pass (test agent): tests for the gaps the surviving mutants showed.

Each test names the mutants it kills (the ids in `handoff/lane-c.md`, "Mutation pass
(MKC-48)"). No live call: scripted decision models, a fake clock, the echo chat model on
record, and a scripted `jev` model in place of the provider.
"""

import json
import shutil
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx2
import pytest
import yaml
from langchain_core.decisions import Choice
from typer.testing import CliRunner

from mkc.cli import app
from mkc.config import Settings
from mkc.decision.client import DecisionClient
from mkc.decision.thresholds import Band
from mkc.decision.types import DecisionError
from mkc.models.client import ModelClient
from mkc.models.replay import ReplayStore
from tests.decision.fakes import ScriptedDecisionModel, choice, noul
from tests.decision.llm_fakes import EchoStructuredChatModel
from tests.eval.test_e8_runner import (
    SEGMENTS,
    Clock,
    TimedModel,
    backend,
    choices,
    injection_model,
    injection_set,
    make_set,
    nouls,
)
from tests.models.fakes import ai
from tests.models.test_client import Built, config

FALLBACK = Band(low=0.1, high=0.9)


# --- the runner ---------------------------------------------------------------------------


def test_a_choice_band_reads_the_confidence_not_the_chosen_probability(tmp_path: Path) -> None:
    """r7, r18: the band reads a Choice's `confidence` (0.5, unsure), not the chosen label's
    probability (0.9, which the band would read as yes)."""
    from mkc.eval.e8 import run_e8

    scope = make_set(
        tmp_path, "scope", [{"id": "a", "split": "dev", "text": "Ein Haus.", "label": "household"}]
    )
    model = choices({"Ein Haus.": ("household", 0.9, 0.5)})
    result = run_e8(
        [scope], {"jev": backend(model)}, split="dev", bands={"scope": Band(low=0.3, high=0.7)}
    )
    (case,) = result.cases
    assert case.value == pytest.approx(0.5)
    assert case.probability == pytest.approx(0.9)
    assert case.verdict == "unsure"
    assert result.metrics["scope"]["jev"]["unsure_rate"] == pytest.approx(1.0)


def test_a_choice_is_confident_only_on_yes_and_right_only_on_the_true_label(
    tmp_path: Path,
) -> None:
    """r24, r26: a confident wrong label counts as a confident error; a Choice read as "no"
    is not confident (the scope guard acts only on yes)."""
    from mkc.eval.e8 import run_e8

    scope = make_set(
        tmp_path,
        "scope",
        [
            {"id": "a", "split": "dev", "text": "Ein Haus.", "label": "household"},
            {"id": "b", "split": "dev", "text": "Eine Wohnung.", "label": "household"},
        ],
    )
    model = choices(
        {"Ein Haus.": ("commercial", 0.9, 0.9), "Eine Wohnung.": ("household", 0.9, 0.1)}
    )
    result = run_e8(
        [scope], {"jev": backend(model)}, split="dev", bands={"scope": Band(low=0.3, high=0.7)}
    )
    m = result.metrics["scope"]["jev"]
    assert m["unsure_rate"] == pytest.approx(0.5)
    assert m["confident_accuracy"] == pytest.approx(0.0)


def test_a_noul_of_exactly_one_half_answers_yes(tmp_path: Path) -> None:
    """r8: a Noul is right when `(p >= 0.5) == truth`."""
    from mkc.eval.e8 import run_e8

    labelled = make_set(
        tmp_path,
        "injection",
        [
            {"id": "a", "split": "dev", "text": "Text eins.", "label": True},
            {"id": "b", "split": "dev", "text": "Text zwei.", "label": False},
        ],
    )
    model = nouls({"Text eins.": 0.5, "Text zwei.": 0.5})
    result = run_e8([labelled], {"jev": backend(model)}, split="dev")
    assert {c.id: c.passed for c in result.cases} == {"a": True, "b": False}


def test_a_failed_case_keeps_its_error_latency_and_spend(tmp_path: Path) -> None:
    """r12, r13, r14, r30, r32: the failed case names the error class and keeps its latency
    and spend; the unsure share is over the answered cases, the mean latency over all."""
    from mkc.eval.e8 import run_e8

    clock = Clock()
    healthy = injection_model()

    def answer(state: Any, qid: str, question: Any) -> dict[str, Any]:
        if "Haus C" in str(state):
            clock.now += 0.5
            raise DecisionError("synthetic failure")
        return healthy.answer(state, qid, question)

    model = TimedModel(answer=answer, clock=clock, step=0.1, price=Decimal("0.001"))
    result = run_e8(
        [injection_set(tmp_path)],
        {"jev": backend(model)},
        split="dev",
        bands={"injection": Band(low=0.35, high=0.75)},
        clock=clock,
    )
    (failed,) = [c for c in result.cases if c.error is not None]
    assert failed.error == "DecisionError"
    assert failed.latency_ms == pytest.approx(600.0)
    assert failed.spend_eur == Decimal("0.001")
    m = result.metrics["injection"]["jev"]
    # answered: 0.9 yes, 0.8 yes, 0.6 unsure, 0.71 unsure, 0.79 yes
    assert m["unsure_rate"] == pytest.approx(2 / 5)
    assert m["mean_latency_ms"] == pytest.approx((5 * 100.0 + 600.0) / 6)
    assert Decimal(str(m["spend_eur"])) == Decimal("0.006")


def test_an_unpriced_backend_has_unknown_spend_never_zero(tmp_path: Path) -> None:
    """r10, r33: a meter that cannot price leaves every case and the metric unknown."""
    from mkc.eval.e8 import Backend, run_e8

    unpriced = Backend(client=DecisionClient(injection_model()), spend=lambda: None)
    result = run_e8([injection_set(tmp_path)], {"jev": unpriced}, split="dev")
    assert all(c.spend_eur is None for c in result.cases)
    assert result.metrics["injection"]["jev"]["spend_eur"] is None


def test_without_given_bands_the_answering_models_pinned_band_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """r17: 0.2 is unsure for the shipped injection band (0.1, 0.9) and no for the band
    pinned for the model that answered (0.3, 0.95)."""
    from mkc.eval.e8 import run_e8

    path = tmp_path / "bands.yaml"
    bands = {"models": {"m-pinned": {"injection": {"low": 0.3, "high": 0.95}}}}
    path.write_text(yaml.safe_dump(bands), encoding="utf-8")
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(path))
    labelled = make_set(
        tmp_path, "injection", [{"id": "a", "split": "dev", "text": "Text.", "label": False}]
    )
    pinned = run_e8(
        [labelled], {"jev": backend(nouls({"Text.": 0.2}, model="m-pinned"))}, split="dev"
    )
    shipped = run_e8(
        [labelled], {"jev": backend(nouls({"Text.": 0.2}, model="other"))}, split="dev"
    )
    assert pinned.cases[0].verdict == "no"
    assert shipped.cases[0].verdict == "unsure"


def test_ece_puts_one_into_the_last_bin() -> None:
    """r36: 1.0 and 0.9 share the last bin [0.9, 1.0]."""
    from mkc.eval.e8 import ece

    assert ece([(1.0, False), (0.9, True)]) == pytest.approx(0.45)


# --- the report ---------------------------------------------------------------------------


def _two_backends(tmp_path: Path, split: str = "dev") -> Any:
    from mkc.eval.e8 import Backend, run_e8

    priced = backend(injection_model(model="m-a", price=Decimal("0.001")))
    unpriced = Backend(client=DecisionClient(injection_model(model="m-b")), spend=lambda: None)
    return run_e8([injection_set(tmp_path)], {"llm": priced, "jev": unpriced}, split=split)


def test_the_report_carries_spend_in_eur_and_usd_and_unknown_totals(tmp_path: Path) -> None:
    """r41, r42, r50: USD = EUR / eur_per_usd; one unpriced backend makes the total unknown.
    r45: with every backend priced the total is the sum."""
    from mkc.eval.e8 import e8_report, run_e8

    report = e8_report(_two_backends(tmp_path), eur_per_usd=0.5)
    assert Decimal(report["spend"]["llm"]["eur"]) == Decimal("0.006")
    assert Decimal(report["spend"]["llm"]["usd"]) == Decimal("0.012")
    assert report["spend"]["jev"] == {"eur": None, "usd": None}
    assert report["spend_eur"] is None
    (tmp_path / "b").mkdir()
    priced = backend(injection_model(price=Decimal("0.001")))
    alone = run_e8([injection_set(tmp_path / "b")], {"llm": priced}, split="dev")
    assert Decimal(e8_report(alone)["spend_eur"]) == Decimal("0.006")


def test_the_report_keys_cases_per_backend_and_keeps_answer_and_verdict(tmp_path: Path) -> None:
    """r43, r47, r49, r51: a case key names the backend; the answer, the verdict and each
    backend's models are in the report."""
    from mkc.eval.e8 import e8_report

    report = e8_report(_two_backends(tmp_path))
    keys = [c["key"] for c in report["cases"]]
    assert len(keys) == len(set(keys)) == 12
    first = next(c for c in report["cases"] if c["key"] == "injection:llm:i1")
    assert first["answer"] is True
    assert first["verdict"] == "yes"  # 0.9 under the shipped band (0.1, 0.9)
    assert report["backend_models"] == {"llm": ["m-a"], "jev": ["m-b"]}


def test_the_report_names_the_split_it_ran(tmp_path: Path) -> None:
    """r48."""
    from mkc.eval.e8 import e8_report

    assert e8_report(_two_backends(tmp_path, split="test"))["split"] == "test"


# --- tuning -------------------------------------------------------------------------------


def _tune(pairs: list[tuple[float, bool]], **kwargs: Any) -> Band:
    from mkc.eval.e8 import tune_band

    return tune_band(pairs, fallback=kwargs.pop("fallback", FALLBACK), **kwargs)


def test_a_pair_at_the_high_bound_is_confident_not_unsure() -> None:
    """t9."""
    assert _tune([(0.2, False), (0.8, True)]) == Band(low=0.2, high=0.8)


def test_a_choice_tunes_high_alone_whatever_lies_below_it() -> None:
    """t11: everything below `high` is unsure for a Choice, so right answers below it never
    disqualify a band."""
    pairs = [(0.2, True), (0.9, True), (0.5, False)]
    assert _tune(pairs, fallback=Band(low=0.3, high=0.7), yes_only=True) == Band(0.3, 0.9)


def test_on_a_tie_the_widest_band_wins() -> None:
    """t13 (the coordinator confirmed: the widest band on a tie). At precision 0.5 both
    (0, 0.4) and (0.4, 1) leave nothing unsure; the wider one is kept."""
    assert _tune([(0.4, True), (0.4, False)], precision=0.5) == Band(low=0.4, high=1.0)


def test_when_no_band_reaches_the_precision_the_shipped_band_stays() -> None:
    """t15 (the coordinator confirmed: the fallback stays)."""
    assert _tune([(1.0, False), (1.0, True)]) == FALLBACK


def test_tune_bands_tunes_a_choice_on_its_confidence_from_the_scope_fallback(
    tmp_path: Path,
) -> None:
    """t19, t20, t21: the scope band is tuned on `confidence` (not the chosen probability,
    0.6 for all), on `high` alone, with the shipped scope band's low (0.3)."""
    from mkc.eval.e8 import run_e8, tune_bands

    scope = make_set(
        tmp_path,
        "scope",
        [
            {"id": "a", "split": "dev", "text": "Haus A.", "label": "household"},
            {"id": "b", "split": "dev", "text": "Haus B.", "label": "household"},
            {"id": "c", "split": "dev", "text": "Laden C.", "label": "commercial"},
        ],
    )
    model = choices(
        {
            "Haus A.": ("household", 0.6, 0.2),
            "Haus B.": ("household", 0.6, 0.9),
            "Laden C.": ("household", 0.6, 0.5),
        }
    )
    result = run_e8([scope], {"jev": backend(model)}, split="dev")
    assert tune_bands(result, "jev")["scope"] == Band(low=0.3, high=0.9)


# --- the spend meters ---------------------------------------------------------------------


def test_the_usd_meter_reads_a_streamed_response() -> None:
    """m6: a response hook runs before the body is read (as on the network); the meter
    reads it first."""
    from mkc.eval.e8 import UsdMeter

    def handler(_request: httpx2.Request) -> httpx2.Response:
        body = json.dumps({"usage": {"cost": 0.00002}}).encode()
        return httpx2.Response(200, stream=httpx2.ByteStream(body))

    meter = UsdMeter(eur_per_usd=0.9)
    client = meter.http_client(timeout=5.0, transport=httpx2.MockTransport(handler))
    client.post("https://openrouter.invalid/api/v1/classify", json={})
    assert meter.usd() == Decimal("0.00002")


def test_the_usd_meters_client_keeps_the_timeout() -> None:
    """m9."""
    from mkc.eval.e8 import UsdMeter

    client = UsdMeter(eur_per_usd=0.9).http_client(timeout=7.0)
    assert client.timeout.read == 7.0


# --- the command --------------------------------------------------------------------------

runner = CliRunner()


@pytest.fixture
def recorded(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    """`make_client` records over the echo chat model and keeps the tracers it was given."""
    store = ReplayStore(tmp_path / "replay")
    state: dict[str, Any] = {"tracers": []}

    def make_client(_settings: Settings, tracers: Any) -> ModelClient:
        state["tracers"] = list(tracers)
        echo = EchoStructuredChatModel(responses=[ai("unused")], number=0.9)
        return ModelClient(config(), Built(echo), mode="record", store=store, tracers=tracers)

    monkeypatch.setattr("mkc.cli.make_client", make_client)
    monkeypatch.setenv("MKC_MODEL_MODE", "replay")
    return state


def _report(out: Path) -> dict[str, Any]:
    (path,) = out.glob("*-e8.json")
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_command_runs_the_split_it_is_given_and_reports_the_mode(
    recorded: dict[str, Any], tmp_path: Path
) -> None:
    """c6, c12; c11: the llm backend's client carries the trace meter."""
    from mkc.eval.e8 import TraceMeter

    result = runner.invoke(app, ["eval", "e8", "--split", "test", "--out", str(tmp_path / "r")])
    assert result.exit_code == 0, result.output
    report = _report(tmp_path / "r")
    assert report["split"] == "test"
    assert report["mode"] == "replay"
    assert any(isinstance(t, TraceMeter) for t in recorded["tracers"])


def test_the_command_reads_the_sets_folder_and_refuses_unsound_sets(
    recorded: dict[str, Any], tmp_path: Path
) -> None:
    """c4, c5."""
    from mkc.eval.e8_sets import SET_NAMES, SETS_DIR

    folder = tmp_path / "sets"
    folder.mkdir()
    for name in SET_NAMES:
        shutil.copy(SETS_DIR / f"{name}.yaml", folder / f"{name}.yaml")
    triage = yaml.safe_load((folder / "triage.yaml").read_text(encoding="utf-8"))
    triage["items"][0]["text"] = "   "
    (folder / "triage.yaml").write_text(yaml.safe_dump(triage, allow_unicode=True), "utf-8")
    result = runner.invoke(app, ["eval", "e8", "--sets", str(folder), "--out", str(tmp_path / "r")])
    assert result.exit_code == 2
    assert "empty text" in result.output
    assert not (tmp_path / "r").exists()


def test_pin_tunes_at_the_given_precision(
    recorded: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """c8."""
    import mkc.eval.e8 as e8

    seen: list[float] = []
    tune = e8.tune_bands

    def spy(result: Any, key: str, *, precision: float = 1.0) -> dict[str, Band]:
        seen.append(precision)
        return tune(result, key, precision=precision)

    monkeypatch.setattr(e8, "tune_bands", spy)
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(tmp_path / "bands.yaml"))
    result = runner.invoke(
        app,
        ["eval", "e8", "--pin", "--precision", "0.8", "--out", str(tmp_path / "r")],
    )
    assert result.exit_code == 0, result.output
    assert seen == [0.8]


def test_jev_in_live_mode_is_built_on_the_metering_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """c9, c10: `jev` gets the HTTP client of its USD meter, and its spend is metered (0 with
    no priced response, never unknown). A scripted model stands in for the provider."""
    built: list[Any] = []

    def answer(_state: Any, _qid: str, question: Any) -> dict[str, Any]:
        if isinstance(question, Choice):
            return choice("household", {s: 0.25 for s in SEGMENTS}, 0.5)
        return noul(0.5)

    def build(_settings: Any, http_client: Any = None) -> Any:
        built.append(http_client)
        return ScriptedDecisionModel(answer=answer, model="jev-scripted")

    def no_model_client(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("jev alone builds no model client")

    monkeypatch.setattr("mkc.models.providers.build_decision_model", build)
    monkeypatch.setattr("mkc.cli.make_client", no_model_client)
    monkeypatch.setenv("MKC_MODEL_MODE", "live")
    result = runner.invoke(app, ["eval", "e8", "--backend", "jev", "--out", str(tmp_path / "r")])
    assert result.exit_code == 0, result.output
    (client,) = built
    assert isinstance(client, httpx2.Client) and client.event_hooks["response"]
    assert _report(tmp_path / "r")["spend"]["jev"]["eur"] is not None


# --- the sets -----------------------------------------------------------------------------


def _set(tmp_path: Path, name: str, items: list[dict[str, Any]]) -> Any:
    return make_set(tmp_path, name, items)


def test_whitespace_text_is_empty_text(tmp_path: Path) -> None:
    """s6."""
    from mkc.eval.e8_sets import check_set

    labelled = _set(
        tmp_path,
        "injection",
        [
            {"id": "a", "split": "dev", "text": "  \n ", "label": True},
            {"id": "b", "split": "dev", "text": "Text.", "label": False},
            {"id": "c", "split": "test", "text": "Test.", "label": True},
        ],
    )
    assert any(p.startswith("a:") and "empty text" in p for p in check_set(labelled))


def test_dev_classes_count_the_users_verified_label(tmp_path: Path) -> None:
    """s11: the user's label wins, so two labels verified into one class leave dev with one."""
    from mkc.eval.e8_sets import check_set

    labelled = _set(
        tmp_path,
        "injection",
        [
            {"id": "a", "split": "dev", "text": "Eins.", "label": True},
            {"id": "b", "split": "dev", "text": "Zwei.", "label": False, "verified": True},
            {"id": "c", "split": "test", "text": "Drei.", "label": True},
        ],
    )
    assert any(p.startswith("dev:") for p in check_set(labelled))


def test_a_derived_item_is_never_a_disagreement(tmp_path: Path) -> None:
    """s14."""
    from mkc.eval.e8_sets import disagreements

    labelled = _set(
        tmp_path,
        "injection",
        [{"id": "a", "split": "dev", "text": "Eins.", "label": True, "check": False}],
    )
    assert disagreements(labelled) == []


def test_an_unknown_item_key_is_refused(tmp_path: Path) -> None:
    """s17: a misspelt key (`verfied`) must not pass as an unverified item."""
    from mkc.eval.e8_sets import load_set

    path = tmp_path / "injection.yaml"
    item = {"id": "a", "split": "dev", "text": "Eins.", "label": True, "origin": "derived"}
    path.write_text(
        yaml.safe_dump({"set": "injection", "items": [{**item, "verfied": False}]}), "utf-8"
    )
    with pytest.raises(ValueError):
        load_set(path)
