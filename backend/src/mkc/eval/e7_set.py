"""The E7 "why" question set and its check (MKC-52, feature 74, decisions 152 and 153).

One YAML file, the repo's `eval/e7/questions.yaml` (the `eval/e8/` layout: `set:` and
`items:`). A question names the law paragraphs it rests on (`source`) and has gold-passage
slots: the corpus passages a good retrieval finds, as `(source_id, source_ref)`. A slot is
drafted by one model and cross-checked by a second (`check`); the user verifies only the
disagreements (`verified`), all in MKC-365. Until then a slot is unverified, and may be
empty.

A question may name a `record_key`: the approved catalogue record its "why" is about. E7's
judged metrics answer it through the product's own "ask why" path (decision 152); a question
without one gets the retrieval metrics only.

`check_questions` lists structural problems, each naming the item id or the split; an
unverified set is a sound one. The models check the shape only, so every rule about one item
is reported with its id.
"""

import re
from collections import Counter
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from mkc.eval.paths import eval_path
from mkc.rag.sources import DEFAULT_SOURCES_PATH, load_sources

SET_FILE = eval_path("e7", "questions.yaml")  # MKC-626: MKC_EVAL_DIR
SPLITS = ("dev", "test")

_SOURCE = re.compile(r"^(MsbG|EnWG) §§? \d+[a-z]?\b")
"""Starts with the law and a paragraph: `MsbG § 29`, `EnWG § 14a`, `MsbG §§ 29, 30`."""
_RECORD_KEY = re.compile(r"^[^:\s]+:\S+$")

_STRICT = ConfigDict(frozen=True, extra="forbid")

GoldKey = tuple[str, str]


class GoldSlot(BaseModel):
    model_config = _STRICT

    source_id: str | None
    """A corpus source id (`backend/data/corpus_sources.yaml`); null until drafted."""
    source_ref: str | None
    """A chunk reference such as `§ 14a Abs. 1`; null until drafted."""
    check: bool | None = None
    """The cross-check model agrees with the draft."""
    verified: bool | None = None
    """The user's verdict; null = unverified."""

    @property
    def drafted(self) -> bool:
        return self.source_id is not None and self.source_ref is not None


class Question(BaseModel):
    model_config = _STRICT

    id: str = Field(min_length=1)
    split: str
    question: str
    """The text E7 sends to the retriever, unchanged."""
    source: str
    gold: list[GoldSlot]
    record_key: str | None = None
    """The approved record the question is about (`<operator>:<number>`), if any."""

    @property
    def gold_keys(self) -> set[GoldKey]:
        """The drafted slots the user has not rejected: what E7 scores against."""
        return {
            (slot.source_id, slot.source_ref)
            for slot in self.gold
            if slot.source_id is not None
            and slot.source_ref is not None
            and slot.verified is not False
        }


class QuestionSet(BaseModel):
    model_config = _STRICT

    name: str = Field(alias="set", pattern="^e7$")
    items: list[Question]


def load_questions(path: Path) -> QuestionSet:
    """Read the set file; a file of the wrong shape is a `ValueError`."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected `set:` and `items:`")
    return QuestionSet.model_validate(data)


def _item_problems(item: Question, source_ids: set[str]) -> list[str]:
    problems = []
    if item.split not in SPLITS:
        problems.append(f"{item.id}: split {item.split!r} is not dev or test")
    if not item.question.strip():
        problems.append(f"{item.id}: empty question")
    if not _SOURCE.match(item.source):
        problems.append(f"{item.id}: source {item.source!r} is not `MsbG § n…` or `EnWG § n…`")
    if item.record_key is not None and not _RECORD_KEY.match(item.record_key):
        problems.append(f"{item.id}: record_key {item.record_key!r} is not <operator>:<number>")
    if not item.gold:
        problems.append(f"{item.id}: needs at least one gold slot")
    for slot in item.gold:
        if (slot.source_id is None) != (slot.source_ref is None):
            problems.append(f"{item.id}: a gold slot needs both source_id and source_ref")
        if slot.source_id is not None and slot.source_id not in source_ids:
            problems.append(f"{item.id}: unknown corpus source id {slot.source_id!r}")
        if slot.source_ref is not None and not slot.source_ref.strip():
            problems.append(f"{item.id}: a gold slot has an empty source_ref")
    return problems


def check_questions(questions: QuestionSet) -> list[str]:
    """The set's structural problems, each naming the item id or the split; empty when
    sound. A question's text is unique in the whole set: a dev question must not be scored
    again in test, and the product-path answerer finds a question's record by its text."""
    source_ids = {source.id for source in load_sources(DEFAULT_SOURCES_PATH)}
    problems: list[str] = []
    counts = Counter(item.id for item in questions.items)
    problems += [f"{i}: duplicate id ({n} items)" for i, n in counts.items() if n > 1]
    seen: dict[str, str] = {}
    for item in questions.items:
        problems += _item_problems(item, source_ids)
        text = item.question.strip()
        if text and text in seen:
            problems.append(f"{item.id}: same question as item {seen[text]}")
        seen.setdefault(text, item.id)
    for split in SPLITS:
        if not any(item.split == split for item in questions.items):
            problems.append(f"{split}: the split is empty")
    return problems


def disagreements(questions: QuestionSet) -> list[str]:
    """The ids of the items with a drafted slot whose cross-check disagrees and which the
    user has not verified yet: what the user's form shows (MKC-365)."""
    return [
        item.id
        for item in questions.items
        if any(s.drafted and s.check is False and s.verified is None for s in item.gold)
    ]
