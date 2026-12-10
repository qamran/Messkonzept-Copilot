"""MKC-620.5: the user's blind LBS calibration (the user's choices, 09.12.2026).

`calibration_form(reports)` picks two LBS reasons per concept (seeded by the concept, so the
same reports give the same form), each with the masked facts and the code, without the model
and without any judge grade; the user writes a verdict (`follows`, `weak`, `unsupported`) into
each. `agreement(form, judge_report)` gives the judge's agreement with the user's labels:
`pending` while no item is labelled.
"""

from pathlib import Path
from typing import Any

import yaml

from tests.eval.e6_fixtures import INFER_B
from tests.eval.test_e6_judge_pass import Judge, judged, reports
from tests.models.fakes import ai


def form(tmp_path: Path) -> dict[str, Any]:
    from mkc.eval import e6_judge

    return e6_judge.calibration_form(reports(tmp_path), per_concept=2)


def test_the_form_is_blind_and_seeded(tmp_path: Path) -> None:
    first = form(tmp_path)
    (tmp_path / "again").mkdir()
    second = form(tmp_path / "again")
    assert first == second
    text = yaml.safe_dump(first, allow_unicode=True)
    assert INFER_B not in text and "m-infer" not in text
    assert first["items"]
    for item in first["items"]:
        assert set(item) == {"id", "key", "facts", "code", "rationale", "verdict"}
        assert item["verdict"] is None


def test_agreement_is_pending_until_labelled(tmp_path: Path) -> None:
    from mkc.eval import e6_judge

    report = judged(tmp_path, Judge(responses=[ai("unused")]))
    assert e6_judge.agreement(form(tmp_path), report)["status"] == "pending"


def test_agreement_counts_the_labelled_items(tmp_path: Path) -> None:
    from mkc.eval import e6_judge

    report = judged(tmp_path, Judge(responses=[ai("unused")]))  # the fake: all `follows`
    filled = form(tmp_path)
    filled["items"][0]["verdict"] = "follows"
    if len(filled["items"]) > 1:
        filled["items"][1]["verdict"] = "unsupported"
    found = e6_judge.agreement(filled, report)
    labelled = min(2, len(filled["items"]))
    assert found["status"] == "labelled"
    assert found["labelled"] == labelled
    assert found["agreed"] == 1
    assert found["share"] == 1 / labelled


def test_the_cli_writes_the_form(tmp_path: Path) -> None:
    import json

    from typer.testing import CliRunner

    from mkc.cli import app

    first, second = reports(tmp_path)
    paths = []
    for n, report in enumerate((first, second)):
        path = tmp_path / f"r{n}.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        paths += ["--report", str(path)]
    out = tmp_path / "form.yaml"
    result = CliRunner().invoke(app, ["eval", "e6-calibration", *paths, "--out", str(out)])
    assert result.exit_code == 0, result.output
    written = yaml.safe_load(out.read_text(encoding="utf-8"))
    from mkc.eval import e6_judge

    assert written == e6_judge.calibration_form([first, second], per_concept=2)
    assert written["items"]
