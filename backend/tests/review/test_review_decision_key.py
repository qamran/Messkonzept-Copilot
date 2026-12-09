"""MKC-621 (the Fable review of PR #619, note 1): a stored decision check (decision 293) is
keyed on what actually answers it: the resolved `decide` provider and model (a changed
`models.yaml` default too, not only a stored model setting), the `decide` prompt as sent
(its version and text) and the decision bands that read the answer. Each change makes the
next queue load ask again; an unchanged setup asks nothing.
"""

import shutil
from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import ModelSetting
from mkc.models.config import DEFAULT_MODELS_FILE
from tests.review.desk import Desk
from tests.review.test_review_decision_store import Counting, _load

DECIDE_LINE = "  decide: {provider: openrouter, model: google/gemini-3.5-flash-lite}"


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    """A models file and a bands file of the test's own, named by the settings."""
    models = tmp_path / "models.yaml"
    shutil.copyfile(DEFAULT_MODELS_FILE, models)
    assert DECIDE_LINE in models.read_text(encoding="utf-8")
    bands = tmp_path / "decision_bands.yaml"
    bands.write_text("models: {}\n", encoding="utf-8")
    monkeypatch.setenv("MKC_MODELS_FILE", str(models))
    monkeypatch.setenv("MKC_DECISION_BANDS_FILE", str(bands))
    return {"models": models, "bands": bands}


def _first_load(sessions: sessionmaker[Session]) -> tuple[Desk, Counting, int]:
    desk = Desk(sessions)
    desk.pending("Konzept A")
    stub = Counting()
    _load(desk, stub)
    assert stub.calls > 0
    return desk, stub, stub.calls


def test_an_unchanged_setup_asks_nothing(
    sessions: sessionmaker[Session], setup: dict[str, Path]
) -> None:
    desk, stub, made = _first_load(sessions)
    _load(desk, stub)
    assert stub.calls == made


def test_a_changed_models_file_default_checks_again(
    sessions: sessionmaker[Session], setup: dict[str, Path]
) -> None:
    desk, stub, made = _first_load(sessions)
    path = setup["models"]
    text = path.read_text(encoding="utf-8")
    changed = DECIDE_LINE.replace("gemini-3.5-flash-lite", "gemini-3.8-flash")
    path.write_text(text.replace(DECIDE_LINE, changed), encoding="utf-8")
    _load(desk, stub)
    assert stub.calls > made


def test_a_new_decide_prompt_version_checks_again(
    sessions: sessionmaker[Session], setup: dict[str, Path]
) -> None:
    desk, stub, made = _first_load(sessions)
    with sessions.begin() as session:
        session.add(
            ModelSetting(
                kind="prompt",
                key="decide",
                reset=False,
                reason="test",
                created_by="user_admin_1",
                value={"part": "Task", "text": "Answer the questions. "},
            )
        )
    _load(desk, stub)
    assert stub.calls > made


def test_changed_bands_check_again(sessions: sessionmaker[Session], setup: dict[str, Path]) -> None:
    desk, stub, made = _first_load(sessions)
    setup["bands"].write_text(
        "models:\n"
        "  openrouter:google/gemini-3.5-flash-lite:\n"
        "    injection: {low: 0.05, high: 0.95}\n",
        encoding="utf-8",
    )
    _load(desk, stub)
    assert stub.calls > made


def test_a_reworded_question_checks_again(
    sessions: sessionmaker[Session], setup: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The questions and the rubric go into the system message beside the prompt: a reworded
    one is another check (the advisor's note on MKC-621)."""
    from mkc.decision import wiring

    desk, stub, made = _first_load(sessions)
    monkeypatch.setattr(wiring, "REVIEW_RUBRIC", [*wiring.REVIEW_RUBRIC[:2], "High: reworded."])
    _load(desk, stub)
    assert stub.calls > made
