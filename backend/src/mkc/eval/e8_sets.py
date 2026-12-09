"""The four E8 labelled sets and their check (MKC-48, feature 68, design 11.4).

One YAML file per set in the repo's `eval/e8/` (`scope`, `stated`, `injection`, `triage`),
synthetic only. An item's `origin` says where its label comes from: `derived` (it follows
from how the text was built) or `drafted` (written by hand or a model; it needs a `check`,
the label of an independent cross-check). The user verifies only the drafted items whose
check disagrees (`disagreements`); their answer goes into `verified`, which wins over the
label ("minimize user verification"). The form (MKC-355, decision 150) writes the answer's
times next to it: `answered_at` (the server's clock) and `opened_at` (when the page was
opened), both optional, so a file without them loads and checks as before.

`check_set` lists structural problems, each naming the item id or the split; a set the user
has not verified yet is still a sound one.
"""

from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from mkc.eval.paths import eval_path

SET_NAMES = ("scope", "stated", "injection", "triage")
SETS_DIR = eval_path("e8")  # MKC-626: MKC_EVAL_DIR, in the image too

SetName = Literal["scope", "stated", "injection", "triage"]
Label = bool | str

_STRICT = ConfigDict(frozen=True, extra="forbid")


class Item(BaseModel):
    model_config = _STRICT

    id: str = Field(min_length=1)
    split: str
    text: str
    label: Label
    fact: str | None = None
    origin: Literal["derived", "drafted"]
    check: Label | None = None
    verified: Label | None = None
    answered_at: datetime | None = None
    opened_at: datetime | None = None

    @property
    def truth(self) -> Label:
        """The user's label when there is one, else the item's."""
        return self.verified if self.verified is not None else self.label


class LabelledSet(BaseModel):
    model_config = _STRICT

    name: SetName = Field(alias="set")
    items: list[Item]


def load_set(path: Path) -> LabelledSet:
    """Read one set file; a file of the wrong shape or an unknown set name is a
    `ValueError`."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected `set:` and `items:`")
    return LabelledSet.model_validate(data)


def _labels(name: str) -> set[Label] | None:
    """The scope labels for `scope`; None for the yes/no sets (labels are bools)."""
    if name != "scope":
        return None
    from mkc.decision.wiring import SCOPE_QUESTION

    return set(SCOPE_QUESTION.criteria)


def _bad(value: Label | None, labels: set[Label] | None) -> bool:
    if value is None:
        return False
    if labels is None:
        return not isinstance(value, bool)
    return isinstance(value, bool) or value not in labels


def _item_problems(name: str, item: Item) -> list[str]:
    from mkc.advisor.facts import FACT_KEYS

    labels = _labels(name)
    problems = []
    for field in ("label", "check", "verified"):
        value = getattr(item, field)
        if _bad(value, labels):
            problems.append(f"{item.id}: {field} {value!r} is not a label of set {name!r}")
    if name == "stated" and item.fact not in FACT_KEYS:
        problems.append(f"{item.id}: needs a fact of {list(FACT_KEYS)}, got {item.fact!r}")
    if name != "stated" and item.fact is not None:
        problems.append(f"{item.id}: only the stated set names a fact")
    if item.split not in ("dev", "test"):
        problems.append(f"{item.id}: split {item.split!r} is not dev or test")
    if not item.text.strip():
        problems.append(f"{item.id}: empty text")
    if item.origin == "drafted" and item.check is None:
        problems.append(f"{item.id}: a drafted item needs a cross-check label (check)")
    return problems


def check_set(labelled: LabelledSet) -> list[str]:
    """The set's structural problems, each naming the item id or the split; empty when
    sound."""
    problems: list[str] = []
    counts = Counter(item.id for item in labelled.items)
    problems += [f"{i}: duplicate id ({n} items)" for i, n in counts.items() if n > 1]
    for item in labelled.items:
        problems += _item_problems(labelled.name, item)
    dev = [i for i in labelled.items if i.split == "dev"]
    test = [i for i in labelled.items if i.split == "test"]
    dev_texts = {i.text.strip(): i.id for i in dev}
    for item in test:
        if item.text.strip() in dev_texts:
            problems.append(f"{item.id}: same text as dev item {dev_texts[item.text.strip()]}")
    if len({i.truth for i in dev}) < 2:
        problems.append("dev: needs at least two classes to tune on")
    if not test:
        problems.append("test: the split is empty")
    return problems


def disagreements(labelled: LabelledSet) -> list[Item]:
    """The drafted items whose cross-check disagrees with the label and which the user has
    not verified yet: what the user's form shows."""
    return [
        item
        for item in labelled.items
        if item.origin == "drafted"
        and item.check is not None
        and item.check != item.label
        and item.verified is None
    ]
