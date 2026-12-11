"""MKC-52.2 (development agent): the set rules the red tests leave open.

- A question may name a `record_key` (decision 152); a malformed one is a problem naming
  the item.
- A question's text is unique in the whole set, not only across the splits: the
  product-path answerer finds a question's record by its text.
"""

from pathlib import Path

from mkc.eval.e7_set import check_questions, load_questions

SET = """\
set: e7
items:
  - id: a1
    split: dev
    question: "Warum A?"
    source: "MsbG § 3"
    record_key: "musterstadt:3"
    gold:
      - {source_id: null, source_ref: null}
  - id: a2
    split: dev
    question: "Warum B?"
    source: "EnWG § 14a"
    gold:
      - {source_id: msbg, source_ref: "§ 3 Abs. 1", check: true, verified: null}
  - id: a3
    split: test
    question: "Warum C?"
    source: "MsbG §§ 29, 30"
    gold:
      - {source_id: null, source_ref: null, check: null, verified: null}
"""


def _problems(tmp_path: Path, text: str) -> list[str]:
    path = tmp_path / "questions.yaml"
    path.write_text(text, encoding="utf-8")
    return check_questions(load_questions(path))


def test_a_record_key_is_optional(tmp_path: Path) -> None:
    path = tmp_path / "questions.yaml"
    path.write_text(SET, encoding="utf-8")
    questions = load_questions(path)
    assert check_questions(questions) == []
    assert [i.record_key for i in questions.items] == ["musterstadt:3", None, None]


def test_a_malformed_record_key_names_the_item(tmp_path: Path) -> None:
    for bad in ("musterstadt", "musterstadt: 3", ":3", ""):
        problems = _problems(tmp_path, SET.replace('"musterstadt:3"', f'"{bad}"'))
        assert len(problems) == 1 and problems[0].startswith("a1:"), (bad, problems)
        assert "record_key" in problems[0]


def test_a_question_repeated_in_one_split_names_the_second_item(tmp_path: Path) -> None:
    problems = _problems(tmp_path, SET.replace("Warum B?", "Warum A?"))
    assert problems == ["a2: same question as item a1"]


def test_a_blank_source_ref_is_no_draft(tmp_path: Path) -> None:
    problems = _problems(tmp_path, SET.replace('"§ 3 Abs. 1"', '" "'))
    assert len(problems) == 1 and problems[0].startswith("a2:")


def test_the_committed_set_names_its_records_and_gold() -> None:
    """MKC-365 set the record keys and the gold passages (decision 332): every question but
    e7-test-02 (its rule is only in a BNetzA source, not in the corpus) is scored; 11 dev and 6
    test questions are judged through the product path. (Before MKC-365 none was.)"""
    from mkc.eval.e7_set import SET_FILE

    items = load_questions(SET_FILE).items
    assert [i.id for i in items if not i.gold_keys] == ["e7-test-02"]
    keyed = [i.split for i in items if i.record_key is not None]
    assert (keyed.count("dev"), keyed.count("test")) == (11, 6)
