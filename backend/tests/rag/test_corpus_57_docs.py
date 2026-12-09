"""MKC-57 (rulings D-57-4 and D-57-5): the runbook's licence notes per source, ADR 004's
corpus line, and `rerank_strict`'s docstring.

Pinned (the test agent's interfaces):
- The runbook has a section whose `## ` heading names `MKC-57`. It names every source id of
  the committed sources file in backticks, the terms page of gesetze-im-internet.de
  (`https://www.gesetze-im-internet.de/hinweise.html`), says that only "chunks and
  citations" are stored, and names the left-out BDEW guides and edi@energy documents.
- ADR 004 names MKC-57.
- `rerank_strict`'s docstring says "Raises the call's error" (MKC-521 review note 1: it
  raises whatever the call raises, not only a `ModelError`), and it does raise any error.
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
ADR = ROOT / "docs" / "adr" / "241120261441-adr-004-rag-and-decision-layer.md"
SOURCES = ROOT / "backend" / "data" / "corpus_sources.yaml"
TERMS = "https://www.gesetze-im-internet.de/hinweise.html"


def _section() -> str:
    text = RUNBOOK.read_text(encoding="utf-8")
    match = re.search(r"^## [^\n]*MKC-57[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    assert match, "no runbook section with MKC-57 in its heading"
    return " ".join(match.group(1).split())


def _ids() -> list[str]:
    data = yaml.safe_load(SOURCES.read_text(encoding="utf-8"))
    return [str(e["id"]) for e in data["sources"]]


@pytest.mark.parametrize("source_id", _ids())
def test_the_runbook_has_a_licence_note_for_each_source(source_id: str) -> None:
    assert f"`{source_id}`" in _section(), source_id


def test_the_runbook_names_the_eeg_sources() -> None:
    section = _section()
    for source_id in ("eeg-3", "eeg-9", "eeg-10a", "eeg-21", "eeg-21b", "eeg-24", "eeg-48"):
        assert f"`{source_id}`" in section, source_id


def test_the_runbook_says_what_is_stored_and_where_the_terms_are() -> None:
    section = _section()
    assert TERMS in section
    assert "chunks and citations" in section.lower()


def test_the_runbook_names_what_was_left_out() -> None:
    section = _section()
    assert "BDEW" in section
    assert "edi@energy" in section


def test_adr_004_names_the_broader_corpus_ticket() -> None:
    assert "MKC-57" in ADR.read_text(encoding="utf-8")


def test_rerank_strict_says_it_raises_the_calls_error() -> None:
    from mkc.rag.rerank import rerank_strict

    doc = " ".join((rerank_strict.__doc__ or "").split())
    assert "Raises the call's error" in doc, doc
    assert "Raises the call's `ModelError`" not in doc, doc


class _Boom:
    """A client whose call raises something that is not a `ModelError`."""

    def prompt(self, prompt_id: str) -> object:
        from mkc.models.prompt_catalog import default_prompt

        return default_prompt(prompt_id)

    def chat_structured(self, *args: object, **kwargs: object) -> object:
        raise RuntimeError("provider bug")


def test_rerank_strict_raises_any_error_of_the_call() -> None:
    from mkc.rag.rerank import rerank_strict
    from mkc.rag.retriever import RetrievedChunk

    chunks = [
        RetrievedChunk(1, 0.03, "§ 10a Abs. 1", "Messstellenbetrieb nach dem Mustergesetz."),
        RetrievedChunk(2, 0.02, "§ 9 Abs. 1", "Technische Vorgaben für Musteranlagen."),
    ]
    with pytest.raises(RuntimeError, match="provider bug"):
        rerank_strict("Frage", chunks, client=_Boom())  # type: ignore[arg-type]
