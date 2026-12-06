"""MKC-523 (ruling A-1): `validate_draft`'s LBS checks read the Codeliste `MKC_LBS_FILE` names.

In the image the repo default points into the venv, where nothing is, so the checks must
take the file from the setting (`mkc.reference.lbs.lbs_path()`). Concept 3's draft states
9992000000133, which the page prints (as in `test_validate_draft.py`'s baseline):

- with a named file that lacks 133, rule (c) reports `lbs_invalid` ("in no structure");
- with a named copy of every structure, the baseline holds and the repo file is never read.

A stated, printed code means no inference, so no model call.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mkc.harness.tools import ToolResult
from tests.extraction.diagrams import PV_PAGE, bench, clean, vision_model
from tests.extraction.validation import (
    CODE,
    LBS_INVALID,
    document,
    draft,
    errors,
    lbs_bullet,
    naming,
    rationale_reply,
    warnings,
)
from tests.reference.lbs_file import repo_reads, write_lbs

PRINTED_PDF = document(pv_extra=[lbs_bullet()])
WITHOUT_133 = ("9992000000018", "9992000000026", "9992000000042")


@pytest.fixture
def db(engine: Engine) -> Iterator[sessionmaker[Session]]:
    clean(engine)
    yield sessionmaker(engine)


def validate(db: sessionmaker[Session]) -> tuple[list[object], ToolResult]:
    b = bench(db, vision_model(rationale_reply()), PRINTED_PDF)
    result = b.call(b.item_env(PV_PAGE), "validate_draft", draft=draft(b.digest))
    return list(b.traces), result


def test_the_lbs_checks_read_the_file_the_setting_names(
    db: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MKC_LBS_FILE", str(write_lbs(tmp_path, WITHOUT_133)))
    traces, result = validate(db)
    assert naming(errors(result), LBS_INVALID, CODE), (
        "133 is in no structure of MKC_LBS_FILE's Codeliste, yet no lbs_invalid: the checks"
        f" read the repo file ({result.data})"
    )
    assert traces == []


def test_the_lbs_checks_never_open_the_repo_file(
    db: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MKC_LBS_FILE", str(write_lbs(tmp_path)))
    opened = repo_reads(monkeypatch)
    _, result = validate(db)
    assert errors(result) == [] and warnings(result) == [], result.data
    assert opened == [], "validate_draft read the repo file although MKC_LBS_FILE names another"
