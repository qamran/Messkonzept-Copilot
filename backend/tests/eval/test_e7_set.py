"""MKC-52 (E7, coordinator ruling 3): the "why" question set and its check.

Success criterion 1: about 20 questions with gold-passage slots, checked by a set check. The
gold passages are drafted by one model and cross-checked by a second in MKC-365; the user
verifies only the disagreements there (MKC-355's form). So this ticket's slots are marked
unverified.

Pinned interface, `mkc.eval.e7_set`:

- `SET_FILE`: the repo's `eval/e7/questions.yaml` (the `eval/e8/` layout: one YAML file,
  `set:` and `items:`, synthetic or public text only).
- `load_questions(path) -> QuestionSet` (`.items`); a file of the wrong shape raises
  `ValueError` (a pydantic `ValidationError` is one).
- One item: `id`, `split` (`dev` or `test`), `question` (the text E7 sends to the retriever
  unchanged), `source` (the law and paragraphs it rests on: `MsbG § 29`, `EnWG § 14a`,
  `MsbG §§ 29, 30`) and `gold`, a list of slots. A slot: `source_id` (a corpus source id of
  `backend/data/corpus_sources.yaml`) and `source_ref` (a chunk reference such as
  `§ 14a Abs. 1`), both null until drafted; `check` (the cross-check model agrees: bool or
  null) and `verified` (the user's verdict: bool or null; null = unverified).
- `item.gold_keys`: the `(source_id, source_ref)` pairs of the drafted slots the user has
  not rejected (`verified` is not False): what E7 scores against.
- `check_questions(questions) -> list[str]`: the structural problems, each naming the item
  id (or the split); empty when sound. An unverified set is a sound one.
- `disagreements(questions) -> list[str]`: the ids of the items with a drafted slot whose
  cross-check disagrees (`check` False) and which the user has not verified yet.

A bad file may be refused by `load_questions` (`ValueError`) or reported by
`check_questions`; the tests accept either.
"""

import importlib
import re
import textwrap
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _set() -> ModuleType:
    return importlib.import_module("mkc.eval.e7_set")


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "questions.yaml"
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


def _problems(tmp_path: Path, text: str) -> list[str] | None:
    """The check's problems, or None when `load_questions` refused the file."""
    module = _set()
    try:
        questions = module.load_questions(_write(tmp_path, text))
    except ValueError:
        return None
    return list(module.check_questions(questions))


def _refused(tmp_path: Path, text: str, *names: str) -> None:
    problems = _problems(tmp_path, text)
    if problems is None:
        return
    assert problems, "the check must refuse this set"
    joined = "\n".join(problems)
    for name in names:
        assert name in joined, (name, problems)


SOUND = """\
set: e7
items:
  - id: q1
    split: dev
    question: "Warum braucht die Wärmepumpe eine Steuerbox?"
    source: "EnWG § 14a"
    gold:
      - {source_id: enwg-14a, source_ref: "§ 14a Abs. 1", check: true, verified: null}
      - {source_id: null, source_ref: null, check: null, verified: null}
  - id: q2
    split: dev
    question: "Warum baut der Messstellenbetreiber ein intelligentes Messsystem ein?"
    source: "MsbG §§ 29, 30"
    gold:
      - {source_id: msbg, source_ref: "§ 29 Abs. 1", check: false, verified: null}
  - id: q3
    split: test
    question: "Warum gibt es einen grundzuständigen Messstellenbetreiber?"
    source: "MsbG § 3"
    gold:
      - {source_id: msbg, source_ref: "§ 3 Abs. 1", check: true, verified: false}
      - {source_id: msbg, source_ref: "§ 2", check: true, verified: true}
"""


def _with(old: str, new: str) -> str:
    assert old in SOUND, old
    return SOUND.replace(old, new, 1)


def test_a_sound_set_loads_and_passes_the_check(tmp_path: Path) -> None:
    module = _set()
    questions = module.load_questions(_write(tmp_path, SOUND))
    assert [i.id for i in questions.items] == ["q1", "q2", "q3"]
    assert module.check_questions(questions) == []
    q1, q2, q3 = questions.items
    assert q1.split == "dev" and q1.source == "EnWG § 14a"
    assert q1.question == "Warum braucht die Wärmepumpe eine Steuerbox?"
    assert q1.gold_keys == {("enwg-14a", "§ 14a Abs. 1")}, "an empty slot is no gold yet"
    assert q2.gold_keys == {("msbg", "§ 29 Abs. 1")}
    assert q3.gold_keys == {("msbg", "§ 2")}, "a slot the user rejected is no gold"


def test_disagreements_are_the_unverified_drafts_the_check_disputes(tmp_path: Path) -> None:
    module = _set()
    questions = module.load_questions(_write(tmp_path, SOUND))
    assert module.disagreements(questions) == ["q2"]


@pytest.mark.parametrize(
    ("old", "new", "names"),
    [
        ("id: q2", "id: q1", ("q1",)),
        ("split: test", "split: train", ("q3",)),
        ('question: "Warum gibt es einen grundzuständigen Messstellenbetreiber?"', 'question: " "',
         ("q3",)),
        ('question: "Warum gibt es einen grundzuständigen Messstellenbetreiber?"',
         'question: "Warum braucht die Wärmepumpe eine Steuerbox?"', ("q3",)),
        ('source: "MsbG § 3"', 'source: "BGB § 3"', ("q3",)),
        ('source: "MsbG § 3"', 'source: "MsbG"', ("q3",)),
        ("source_id: msbg, source_ref: \"§ 29 Abs. 1\"", "source_id: nope, source_ref: \"§ 1\"",
         ("q2", "nope")),
        ("source_id: msbg, source_ref: \"§ 29 Abs. 1\"", "source_id: null, source_ref: \"§ 1\"",
         ("q2",)),
        ("source_id: msbg, source_ref: \"§ 29 Abs. 1\"", "source_id: msbg, source_ref: null",
         ("q2",)),
    ],
)  # fmt: skip
def test_the_check_names_the_item(
    tmp_path: Path, old: str, new: str, names: tuple[str, ...]
) -> None:
    _refused(tmp_path, _with(old, new), *names)


def test_a_question_needs_a_gold_slot(tmp_path: Path) -> None:
    text = _with(
        '      - {source_id: msbg, source_ref: "§ 29 Abs. 1", check: false, verified: null}\n',
        "",
    ).replace('source: "MsbG §§ 29, 30"\n    gold:\n', 'source: "MsbG §§ 29, 30"\n    gold: []\n')
    _refused(tmp_path, text, "q2")


def test_each_split_needs_a_question(tmp_path: Path) -> None:
    _refused(tmp_path, SOUND.replace("split: test", "split: dev"), "test")


def test_a_file_of_the_wrong_shape_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        _set().load_questions(_write(tmp_path, "- just a list\n"))


# --- the committed set --------------------------------------------------------------------


def _committed() -> Any:
    module = _set()
    assert module.SET_FILE == ROOT / "eval" / "e7" / "questions.yaml"
    return module.load_questions(module.SET_FILE)


def test_the_committed_set_passes_the_check() -> None:
    assert _set().check_questions(_committed()) == []


def test_the_committed_set_has_about_twenty_questions_in_both_splits() -> None:
    items = _committed().items
    assert 18 <= len(items) <= 25, len(items)
    splits = {i.split for i in items}
    assert splits == {"dev", "test"}
    assert sum(i.split == "test" for i in items) >= 5, "a held-out side worth reporting"


def test_each_committed_question_rests_on_msbg_or_enwg() -> None:
    for item in _committed().items:
        assert re.match(r"^(MsbG|EnWG) §§? \d+[a-z]?\b", item.source), (item.id, item.source)
    sources = " ".join(i.source for i in _committed().items)
    assert "MsbG" in sources and "EnWG" in sources


def test_only_a_disputed_committed_gold_slot_carries_a_verdict() -> None:
    """MKC-365 (decision 332): a slot both drafts named (`check: true`) stays unverified; a
    verdict sits only on a slot one draft named (`check: false`), decided by Claude Fable 5.2
    for the user. (Before MKC-365 every slot was unverified.)"""
    for item in _committed().items:
        assert item.gold, item.id
        for slot in item.gold:
            if slot.check is not False:
                assert slot.verified is None, (item.id, slot)
            else:
                assert slot.verified is not None, (item.id, slot)


def test_the_set_file_says_how_its_gold_is_verified() -> None:
    head = (ROOT / "eval" / "e7" / "questions.yaml").read_text(encoding="utf-8")[:2000]
    assert head.startswith("#"), "a comment header like eval/e8/'s files"
    assert "MKC-52" in head and "MKC-365" in head and "unverified" in head
