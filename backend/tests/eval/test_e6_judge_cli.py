"""MKC-620.3: `mkc eval e6-judge`, end to end on the test database, fakes and replay only.

`mkc eval e6-judge --report <E6 json> [--report ...] --out DIR --max-eur EUR` reads the E6
reports (one per provider's run), the verified dev gold of their keys, and each concept's
source page; it runs the blind judge pass on role `e6_judge` and writes `<stamp>-e6-judge`
(.json, .md). Explicit paths only: in the image the repo's `eval/` folder does not exist
(MKC-626). The Markdown table never dumps a case's `outputs` (whole drafts).
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from typer.testing import CliRunner

from mkc.cli import app
from tests.eval.e6_fixtures import Fleet
from tests.eval.test_e6_cli import bench, e6, written  # noqa: F401 (the fixture)
from tests.eval.test_e6_judge_pass import Judge
from tests.models.fakes import ai

runner = CliRunner()


def test_the_e6_markdown_leaves_out_the_outputs(tmp_path: Path) -> None:
    from mkc.eval.report import markdown
    from tests.eval.test_e6_runner import run

    report = run(tmp_path, Fleet())
    text = markdown(report, now=datetime(2026, 12, 10, 1, 0))
    assert "outputs" not in text
    assert "'rationale'" not in text and '"rationale"' not in text


def test_e6_judge_writes_its_report(bench: dict[str, Any]) -> None:  # noqa: F811
    result = e6(bench)
    assert result.exit_code == 0, result.output
    (e6_json,) = bench["out"].glob("*-e6.json")
    e6_report = json.loads(e6_json.read_text(encoding="utf-8"))
    # INFER_A is an `anthropic:` model, the judge's family: keep only INFER_B.
    e6_report["cases"] = [c for c in e6_report["cases"] if not c["model"].startswith("anthropic")]
    e6_json.write_text(json.dumps(e6_report), encoding="utf-8")
    judge = Judge(responses=[ai("unused")])
    bench["monkeypatch"].setattr(
        "mkc.models.providers.make_factory", lambda settings: lambda p, m, t: judge
    )
    out = bench["tmp"] / "judged"
    result = runner.invoke(
        app,
        ["eval", "e6-judge", "--report", str(e6_json), "--out", str(out), "--max-eur", "5"],
    )
    assert result.exit_code == 0, result.output
    (path,) = out.glob("*-e6-judge.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["suite"] == "e6-judge"
    assert report["judge"]["model"] == "anthropic:claude-fable-5-2"
    assert report["rows"] and all(r["status"] == "judged" for r in report["rows"])
    assert judge.packets, "the judge was asked"
    assert path.with_suffix(".md").is_file()


def test_e6_judge_needs_a_cap(bench: dict[str, Any], tmp_path: Path) -> None:  # noqa: F811
    report = tmp_path / "r.json"
    report.write_text(json.dumps({"suite": "e6", "cases": []}), encoding="utf-8")
    result = runner.invoke(app, ["eval", "e6-judge", "--report", str(report),
                                 "--out", str(tmp_path / "o")])  # fmt: skip
    assert result.exit_code == 2
    assert "--max-eur" in result.output
