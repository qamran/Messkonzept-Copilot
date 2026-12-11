"""MKC-365 (found in J4), red tests: the E7 set check finds the corpus sources file the way
`mkc corpus load` does (`mkc.rag.sources.sources_path`): `MKC_CORPUS_SOURCES_FILE`, then the
source-tree file, then the image's `/app/data/corpus_sources.yaml`.

Before the fix `check_questions` read `DEFAULT_SOURCES_PATH` only. In the installed image that
path is inside the venv and does not exist, so every `mkc eval e7` failed in production with
`CorpusSourceError` (J4's Job ran with a read-only ConfigMap mount of the image's unchanged
file as a workaround).
"""

from pathlib import Path

import pytest

from mkc.eval import e7_set
from mkc.rag import sources
from tests.rag.conftest import SOURCES_YAML


def _questions(source_id: str) -> e7_set.QuestionSet:
    items = [
        {
            "id": f"e7-{split}-01",
            "split": split,
            "question": f"Warum {split}?",
            "source": "MsbG § 1",
            "gold": [{"source_id": source_id, "source_ref": "§ 1 Abs. 1"}],
        }
        for split in ("dev", "test")
    ]
    return e7_set.QuestionSet.model_validate({"set": "e7", "items": items})


def test_the_check_reads_the_sources_file_the_setting_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "corpus.yaml"
    path.write_text(SOURCES_YAML, encoding="utf-8")
    monkeypatch.setenv("MKC_CORPUS_SOURCES_FILE", str(path))
    assert e7_set.check_questions(_questions("musterg")) == []


def test_in_the_image_the_check_reads_the_shipped_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shipped = tmp_path / "app-data-corpus_sources.yaml"
    shipped.write_text(SOURCES_YAML, encoding="utf-8")
    monkeypatch.delenv("MKC_CORPUS_SOURCES_FILE", raising=False)
    monkeypatch.setattr(sources, "DEFAULT_SOURCES_PATH", tmp_path / "venv" / "missing.yaml")
    monkeypatch.setattr(sources, "IMAGE_SOURCES_PATH", shipped)
    assert e7_set.check_questions(_questions("musterg")) == []
