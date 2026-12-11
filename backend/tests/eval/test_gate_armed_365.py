"""MKC-365 (MKC-35's arming, decision 219 (3) and (5), ruling B8), red tests: the armed gate.

Pinned here:

- **A replay miss fails** (PR #518 note 1). With a recorded baseline, a reply missing on
  replay fails the gate with one line that names the fix, `gate.MISS_LINE` ("record the gate
  subset again in production and commit the recordings"), whether the scorer swallows the
  miss or raises it. A prompt or model change without `--live` runs on replay too, so its
  own recordings decide; there is no "needs the live gate" pass any more.
- **The baseline comes from the base ref** (PR #518 note 2):
  `gate.baseline_from_base(base, *, cwd, head) -> tuple[Baseline, list[str]]` reads
  `eval/gate/baseline.json` at `base` with git. A recorded baseline at the base wins over the
  head's file. When the base has none recorded (or no file) and the head has one, the head's
  is used for that one PR and a line says so ("first armed baseline: read from the head",
  ruling B8 (7)). A base ref git does not know is an error (`ValueError`).
- **`mkc eval gate --gold-file <json>`**: the gold of the test split from a file shaped as
  `mkc eval e6-rescore --gold-file` reads it (`{"items": [{key, split, payload}]}`), so CI
  needs no gold in its database. Without it, the database as before.
- **The repo's gate is armed:** `eval/gate/baseline.json` has `recorded` set and holds run
  30's E1 test scores on the 13 subset keys (report `11122026102230-e1`); `eval/gate/gold.json`
  holds the 13 subset keys of the test split (facts only); `eval/gate/recordings/` holds the
  replies; CI's `eval-gate` job has a database and runs on replay with both files.
"""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

import mkc.cli as cli
from mkc.eval import gate, gate_e1
from mkc.models.client import ModelClient
from mkc.models.replay import ReplayStore
from mkc.models.types import Message, ModelReply, ReplayMiss, Usage
from tests.helpers.cli import strip_ansi
from tests.models.test_client import config

ROOT = Path(__file__).resolve().parents[3]
EXTRACTION = "backend/src/mkc/extraction/validate.py"
PROMPT = "backend/prompts/extract_system.v2.md"
KEYS = ["berlin:1", "berlin:2"]
runner = CliRunner()


def _baseline_data(recorded: str | None = "run 30", accuracy: float = 1.0) -> dict[str, Any]:
    return {
        "suite": "gate",
        "recorded": recorded,
        "metrics": {"accuracy": accuracy},
        "tolerance": {"accuracy": 0.1},
        "cases": [{"key": k, "passed": True} for k in KEYS],
    }


def _baseline(tmp_path: Path, **kwargs: Any) -> gate.Baseline:
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps(_baseline_data(**kwargs)), encoding="utf-8")
    return gate.load_baseline(path)


def _never(*_: Any, **__: Any) -> Any:
    raise AssertionError("no live model in a replay test")


def _swallowing(client: Any) -> dict[str, Any]:
    """A scorer that turns a model error into a failed case, as the harness does."""
    found = []
    for key in KEYS:
        try:
            reply = client.chat("infer_lbs", [Message(role="user", content=key)])
            found.append({"key": key, "passed": reply.text == "PASS"})
        except ReplayMiss:
            found.append({"key": key, "passed": False})
    return {"metrics": {"accuracy": sum(c["passed"] for c in found) / 2}, "cases": found}


class _Pass:
    def __init__(self) -> None:
        self.calls = 0

    def chat(self, role: Any, messages: Any, *, scope: Any = None) -> ModelReply:
        self.calls += 1
        return ModelReply(
            text="PASS",
            usage=Usage(input_tokens=1, output_tokens=1, cost_eur=0.0),
            model_id="fake:gate",
            latency_ms=0,
        )


def _run(changed: list[str], baseline: gate.Baseline, **kwargs: Any) -> gate.GateResult:
    args: dict[str, Any] = {"live": False, "max_eur": 1.0, "pr_body": None}
    return gate.run_gate(changed, baseline=baseline, **{**args, **kwargs})


# --- a replay miss fails -----------------------------------------------------------------


def test_the_miss_line_names_the_fix() -> None:
    assert gate.MISS_LINE == (
        "record the gate subset again in production and commit the recordings"
    )


def test_a_swallowed_replay_miss_fails_with_the_one_line(tmp_path: Path) -> None:
    replay = ModelClient(config(), _never, mode="replay", store=ReplayStore(tmp_path / "r"))
    result = _run(
        [EXTRACTION], _baseline(tmp_path), evaluate=_swallowing, client_for=lambda _: replay
    )
    text = "\n".join(result.lines)
    assert result.passed is False
    assert result.ran is True
    assert gate.MISS_LINE in text
    assert "needs the live gate" not in text
    assert "berlin:1" not in text, "a miss is not reported as a regressed case"


def test_a_replay_miss_raised_by_the_scorer_fails(tmp_path: Path) -> None:
    def evaluate(_client: Any) -> dict[str, Any]:
        raise ReplayMiss("no stored reply")

    result = _run(
        [EXTRACTION], _baseline(tmp_path), evaluate=evaluate, client_for=lambda _: object()
    )
    assert result.passed is False
    assert gate.MISS_LINE in "\n".join(result.lines)


@pytest.mark.parametrize("changed", [[PROMPT], ["backend/src/mkc/models/models.yaml"]])
def test_a_prompt_or_model_change_runs_on_replay_without_live(
    tmp_path: Path, changed: list[str]
) -> None:
    modes: list[str] = []
    fake = _Pass()
    result = _run(
        changed, _baseline(tmp_path), evaluate=_swallowing,
        client_for=lambda mode: modes.append(mode) or fake,
    )  # fmt: skip
    assert modes == ["replay"]
    assert result.ran is True
    assert result.mode == "replay"
    assert result.passed is True
    assert fake.calls == len(KEYS)


def test_a_prompt_change_whose_replies_miss_fails(tmp_path: Path) -> None:
    replay = ModelClient(config(), _never, mode="replay", store=ReplayStore(tmp_path / "r"))
    result = _run([PROMPT], _baseline(tmp_path), evaluate=_swallowing, client_for=lambda _: replay)
    assert result.passed is False
    assert gate.MISS_LINE in "\n".join(result.lines)


def test_live_still_runs_a_prompt_change_live(tmp_path: Path) -> None:
    modes: list[str] = []
    fake = _Pass()
    result = _run(
        [PROMPT], _baseline(tmp_path), live=True, evaluate=_swallowing,
        client_for=lambda mode: modes.append(mode) or fake,
    )  # fmt: skip
    assert modes == ["live"]
    assert result.passed is True


# --- the baseline from the base ref ------------------------------------------------------


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def _repo(tmp_path: Path, base: dict[str, Any] | None) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "gate@example.invalid")
    _git(repo, "config", "user.name", "gate test")
    (repo / "README.md").write_text("x\n", encoding="utf-8")
    if base is not None:
        (repo / "eval" / "gate").mkdir(parents=True)
        (repo / "eval" / "gate" / "baseline.json").write_text(json.dumps(base), encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "branch", "base")
    return repo


def _head_file(tmp_path: Path, data: dict[str, Any]) -> Path:
    path = tmp_path / "head-baseline.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_a_recorded_baseline_at_the_base_wins_over_the_heads(tmp_path: Path) -> None:
    repo = _repo(tmp_path, _baseline_data(accuracy=0.9))
    head = _head_file(tmp_path, _baseline_data(accuracy=0.1))  # a PR that lowered the bar
    baseline, lines = gate.baseline_from_base("base", cwd=repo, head=head)
    assert baseline.metrics == {"accuracy": 0.9}
    assert not any("from the head" in line for line in lines)


@pytest.mark.parametrize("base", [_baseline_data(recorded=None), None])
def test_the_first_armed_baseline_is_read_from_the_head(
    tmp_path: Path, base: dict[str, Any] | None
) -> None:
    repo = _repo(tmp_path, base)
    head = _head_file(tmp_path, _baseline_data(accuracy=0.8))
    baseline, lines = gate.baseline_from_base("base", cwd=repo, head=head)
    assert baseline.armed is True
    assert baseline.metrics == {"accuracy": 0.8}
    assert any("first armed baseline: read from the head" in line for line in lines)


def test_an_unarmed_base_and_head_stay_unarmed(tmp_path: Path) -> None:
    repo = _repo(tmp_path, _baseline_data(recorded=None))
    head = _head_file(tmp_path, _baseline_data(recorded=None))
    baseline, _ = gate.baseline_from_base("base", cwd=repo, head=head)
    assert baseline.armed is False


def test_an_unknown_base_ref_is_an_error(tmp_path: Path) -> None:
    repo = _repo(tmp_path, _baseline_data())
    head = _head_file(tmp_path, _baseline_data())
    with pytest.raises(ValueError, match="no-such-ref"):
        gate.baseline_from_base("no-such-ref", cwd=repo, head=head)


# --- the command -------------------------------------------------------------------------


def _invoke(*args: str) -> tuple[int, str]:
    result = runner.invoke(cli.app, ["eval", "gate", "--base", "origin/main", *args])
    return result.exit_code, strip_ansi(result.output)


def test_the_command_has_a_gold_file_option() -> None:
    code, out = _invoke("--help")
    assert code == 0, out
    assert "--gold-file" in out


def test_gate_gold_reads_the_test_split_of_a_gold_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse() -> Any:
        raise AssertionError("a gold file needs no database")

    monkeypatch.setattr(cli, "_sessions", refuse)
    path = tmp_path / "gold.json"
    items = [
        {"key": "stromnetz-berlin:1", "split": "test", "payload": {"title": "A"}},
        {"key": "stromnetz-berlin:1.2", "split": "dev", "payload": {"title": "B"}},
    ]
    path.write_text(json.dumps({"items": items}), encoding="utf-8")
    gold = cli.gate_gold(path)
    found = gold(["stromnetz-berlin:1", "stromnetz-berlin:1.2", "stromnetz-berlin:9"])
    assert found == {"stromnetz-berlin:1": {"title": "A"}}


def test_the_command_reads_the_baseline_from_the_base_ref(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Any] = []
    monkeypatch.setattr(gate, "changed_files", lambda *_, **__: [EXTRACTION])

    def from_base(base: str, **kwargs: Any) -> tuple[gate.Baseline, list[str]]:
        seen.append(base)
        return _baseline(tmp_path), ["eval gate: first armed baseline: read from the head"]

    def run_gate(changed: Any, **kwargs: Any) -> gate.GateResult:
        seen.append(kwargs["baseline"].recorded)
        return gate.GateResult(True, False, None, 0.0, ["eval gate: spy"])

    monkeypatch.setattr(gate, "baseline_from_base", from_base)
    monkeypatch.setattr(gate, "run_gate", run_gate)
    code, out = _invoke()
    assert code == 0, out
    assert seen == ["origin/main", "run 30"]
    assert "first armed baseline: read from the head" in out


def test_a_replay_miss_exits_1_with_the_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "changed_files", lambda *_, **__: [EXTRACTION])
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps(_baseline_data()), encoding="utf-8")

    def e1_evaluate(*_: Any, **__: Any) -> Any:
        def evaluate(_client: Any) -> Any:
            raise ReplayMiss("no stored reply")

        return evaluate

    monkeypatch.setattr(gate_e1, "e1_evaluate", e1_evaluate)
    monkeypatch.setattr(cli, "make_client", lambda *_: object())
    code, out = _invoke("--baseline", str(path))
    assert code == 1, out
    assert gate.MISS_LINE in out


# --- the repo's armed gate ---------------------------------------------------------------


def test_the_repo_baseline_is_armed_with_run_30s_test_scores() -> None:
    baseline = gate.load_baseline(gate.BASELINE_FILE)
    assert baseline.armed is True
    assert baseline.metrics["exact_match"] == pytest.approx(12 / 13)
    assert baseline.metrics["applications_recall"] == pytest.approx(35 / 37)
    others = {k: v for k, v in baseline.metrics.items()}
    others.pop("exact_match")
    others.pop("applications_recall")
    assert others and all(v == 1.0 for v in others.values())
    assert set(baseline.metrics) == set(baseline.tolerance)
    cases = {c["key"]: c["passed"] for c in baseline.cases}
    assert set(cases) == set(gate_e1.load_subset())
    assert [k for k, ok in cases.items() if not ok] == ["stromnetz-berlin:5.1"]


def test_the_repo_gold_file_holds_the_subset_of_the_test_split() -> None:
    data = json.loads((ROOT / "eval" / "gate" / "gold.json").read_text(encoding="utf-8"))
    items = data["items"]
    assert sorted(i["key"] for i in items) == sorted(gate_e1.load_subset())
    assert {i["split"] for i in items} == {"test"}
    assert all(isinstance(i["payload"], dict) and i["payload"].get("title") for i in items)


def test_the_repo_recordings_are_replies_only() -> None:
    files = sorted((ROOT / "eval" / "gate" / "recordings").glob("*.json"))
    assert len(files) == 165
    for path in files:
        reply = ModelReply.model_validate_json(path.read_text(encoding="utf-8"))
        assert reply.model_id.startswith("openrouter:")


def test_ci_runs_the_gate_on_replay_with_a_database_and_the_gold_file() -> None:
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    job = ci["jobs"]["eval-gate"]
    assert "db" in job["services"]
    env = job["env"]
    assert env["MKC_MODEL_MODE"] == "replay"
    assert env["DATABASE_URL"].startswith("postgresql://")
    runs = "\n".join(str(step.get("run", "")) for step in job["steps"])
    assert "alembic upgrade head" in runs
    assert "mkc eval gate" in runs
    assert "--live" not in runs
    assert "--gold-db" not in runs


def test_the_gold_file_and_the_recordings_are_the_commands_defaults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The paths live in `mkc.eval.gate` only (ruling H12), so the CI job names none."""
    assert gate.GOLD_FILE == ROOT / "eval" / "gate" / "gold.json"
    assert gate.RECORDINGS_DIR == ROOT / "eval" / "gate" / "recordings"
    monkeypatch.setattr(gate, "changed_files", lambda *_, **__: [EXTRACTION])
    monkeypatch.delenv("MKC_MODEL_REPLAY_DIR", raising=False)
    seen: dict[str, Any] = {}

    def gold(path: Any) -> Any:
        seen["gold"] = path
        return lambda keys: {}

    monkeypatch.setattr(cli, "gate_gold", gold)
    monkeypatch.setattr(
        cli, "make_client", lambda s, _t: seen.setdefault("dir", s.model_replay_dir)
    )

    def run_gate(changed: Any, **kwargs: Any) -> gate.GateResult:
        kwargs["client_for"]("replay")
        return gate.GateResult(True, False, None, 0.0, ["eval gate: spy"])

    monkeypatch.setattr(gate, "run_gate", run_gate)
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps(_baseline_data()), encoding="utf-8")
    code, out = _invoke("--baseline", str(path))
    assert code == 0, out
    assert seen == {"gold": gate.GOLD_FILE, "dir": str(gate.RECORDINGS_DIR)}
