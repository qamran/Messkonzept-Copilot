"""The eval sets form (MKC-355, decisions 149 to 151): admin only, used locally.

The user verifies the E8 labelled sets by answering only the disagreements
(`mkc.eval.e8_sets.disagreements`): the drafted items whose cross-check differs from their
label. The set files stay the source of truth (decision 124); an answer is written into the
item's `verified` field, with `answered_at` and `opened_at` next to it, in one atomic write.
A null `verified`, `answered_at` or `opened_at` line in the item is replaced, never repeated,
and the new text must load with a loader that refuses a repeated key (MKC-440, decision 169);
a null line that holds a comment is refused rather than cut.

- `GET /api/eval/disagreements`: the open items of the four sets, in `SET_NAMES` order and
  file order, each with its text, both labels, the question asked, the choices and the set
  file's `version`.
- `POST /api/eval/disagreements/{set}/{id}` with `If-Match: "<version>"` and
  `{"verified": <label>, "opened_at": <ISO datetime, optional>}`: 428 without the header, 412
  when the file changed, 404 for an unknown set or item, 409 for an item that is not open,
  422 for a value that is not a label of the set or an answer that would leave the set
  failing `check_set` (the file is unchanged).
- `GET /api/eval/answers`: the answers given, oldest first, read from the set files.
- `GET /api/eval/sets` (MKC-616): each set summed up (items, derived, drafted, answered,
  open), so the form can say why it has nothing to ask; `GET /api/eval/sets/{set}/items` lists
  a set's items with the question the model is asked.

The directory is `MKC_EVAL_SETS_DIR` (empty: the repo's `eval/`). Where it is missing, as in
the image, every route answers 503 "not available here". 401 without a token, 403 without
the admin role.
"""

import hashlib
import json
import os
import re
import tempfile
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

import yaml
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import AwareDatetime, BaseModel, ConfigDict, StrictBool, StrictStr

from mkc.api.auth import User, require_admin
from mkc.config import Settings
from mkc.eval.e8_sets import (
    SET_NAMES,
    SETS_DIR,
    Item,
    Label,
    LabelledSet,
    check_set,
    disagreements,
)

SUITE = "e8"
DEFAULT_SETS_DIR = SETS_DIR.parent
"""The repo's `eval/`. Read at request time, so a missing folder (the image) is a 503."""

NOT_AVAILABLE = (
    "The eval sets are not available here: this form works only where the API runs next to"
    " the repo's eval/ folder (set MKC_EVAL_SETS_DIR)."
)

Admin = Annotated[User, Depends(require_admin)]
Clock = Callable[[], datetime]

_write_lock = threading.Lock()
_PLAIN = re.compile(r"[a-z][a-z_]*")
_NULL_TAG = "tag:yaml.org,2002:null"


def get_clock() -> Clock:
    """The clock that stamps `answered_at` (tests override it)."""
    return lambda: datetime.now(UTC)


class Answer(BaseModel):
    """The user's label for one item, and when the page that shows it was opened."""

    model_config = ConfigDict(extra="forbid")

    verified: StrictBool | StrictStr
    opened_at: AwareDatetime | None = None


def _unavailable(detail: str = NOT_AVAILABLE) -> HTTPException:
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=detail)


def _sets_dir(settings: Settings) -> Path:
    """The folder holding the E8 set files, or 503 where there is none."""
    root = Path(settings.eval_sets_dir) if settings.eval_sets_dir else DEFAULT_SETS_DIR
    folder = root / SUITE
    if not folder.is_dir():
        raise _unavailable()
    return folder


def _version(raw: bytes) -> str:
    """The set file's version: any change to its bytes changes it."""
    return hashlib.sha256(raw).hexdigest()


class _StrictLoader(yaml.SafeLoader):
    """A safe loader that refuses a mapping with a repeated key (the written file's check)."""


def _unique_mapping(loader: _StrictLoader, node: yaml.MappingNode, deep: bool = False) -> Any:
    keys = [loader.construct_object(key, deep=deep) for key, _value in node.value]
    for index, key in enumerate(keys):
        if key in keys[:index]:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                node.value[index][0].start_mark,
            )
    return loader.construct_mapping(node, deep=deep)


_StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def _parse(raw: bytes, *, strict: bool = False) -> LabelledSet:
    text = raw.decode("utf-8")
    data = yaml.load(text, Loader=_StrictLoader) if strict else yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError("expected `set:` and `items:`")
    return LabelledSet.model_validate(data)


def _read(folder: Path, name: str) -> tuple[bytes, LabelledSet]:
    """One set file's bytes and its content; 503 naming the file when it is missing or
    cannot be read."""
    path = folder / f"{name}.yaml"
    try:
        raw = path.read_bytes()
    except OSError:
        raise _unavailable(f"{NOT_AVAILABLE} Missing file: {SUITE}/{name}.yaml.") from None
    try:
        labelled = _parse(raw)
    except (ValueError, yaml.YAMLError):
        raise _unavailable(
            f"The eval set file {SUITE}/{name}.yaml cannot be read; fix it and reload."
        ) from None
    if labelled.name != name:
        raise _unavailable(f"The eval set file {SUITE}/{name}.yaml names another set.")
    return raw, labelled


def choices(name: str) -> list[Label]:
    """The labels the user picks from: the scope labels, or yes and no."""
    if name != "scope":
        return [True, False]
    from mkc.decision.wiring import SCOPE_QUESTION

    return list(SCOPE_QUESTION.criteria)


def _question(name: str, item: Item) -> str:
    """The wired question the item is asked (what E8 scores)."""
    from mkc.eval.e8 import request

    questions, qid = request(name, item)
    question = questions.get(qid)
    return question.instructions if question is not None else ""


def _open_items(folder: Path) -> list[dict[str, Any]]:
    listed: list[dict[str, Any]] = []
    for name in SET_NAMES:
        raw, labelled = _read(folder, name)
        version = _version(raw)
        for item in disagreements(labelled):
            listed.append(
                {
                    "suite": SUITE,
                    "set": name,
                    "id": item.id,
                    "text": item.text,
                    "label": item.label,
                    "check": item.check,
                    "question": _question(name, item),
                    "choices": choices(name),
                    "version": version,
                }
            )
    return listed


def _summary(folder: Path) -> list[dict[str, Any]]:
    """Per set: its items, how many are derived, drafted and answered, and how many are open
    (its disagreements, what the form asks)."""
    rows: list[dict[str, Any]] = []
    for name in SET_NAMES:
        _raw, labelled = _read(folder, name)
        items = labelled.items
        rows.append(
            {
                "set": name,
                "items": len(items),
                "derived": sum(item.origin == "derived" for item in items),
                "drafted": sum(item.origin == "drafted" for item in items),
                "answered": sum(item.verified is not None for item in items),
                "open": len(disagreements(labelled)),
            }
        )
    return rows


def _etag(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip().removeprefix("W/").strip('"') or None


def _scalar(value: Label) -> str:
    """A label as a YAML scalar: `true`, `false`, a plain word, else a quoted string."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if _PLAIN.fullmatch(value) and yaml.safe_load(value) == value:
        return value
    return json.dumps(value)


def _item_node(text: str, item_id: str) -> yaml.MappingNode | None:
    """The block mapping of the one item with this id, or None."""
    root = yaml.compose(text)
    if not isinstance(root, yaml.MappingNode):
        return None
    found = [
        node
        for key, sequence in root.value
        if key.value == "items" and isinstance(sequence, yaml.SequenceNode)
        for node in sequence.value
        if isinstance(node, yaml.MappingNode)
        and not node.flow_style
        and [v.value for k, v in node.value if k.value == "id"] == [item_id]
    ]
    return found[0] if len(found) == 1 else None


def _cut_nulls(text: str, item_id: str, keys: set[str]) -> str | None:
    """`text` without the item's lines for `keys` (the keys the answer writes) whose value is
    null (`null`, `~` or empty), so the answer's lines do not repeat a key (MKC-440, decision
    169). Every other character is kept. None when the item's block is not found, or a null
    line holds anything else (a comment, the item's dash), which a cut would lose."""
    node = _item_node(text, item_id)
    if node is None:
        return None
    spans: list[tuple[int, int]] = []
    for key, value in node.value:
        if key.value not in keys or value.tag != _NULL_TAG:
            continue
        start = text.rfind("\n", 0, key.start_mark.index) + 1
        end = text.find("\n", value.end_mark.index)
        end = len(text) if end == -1 else end + 1
        before = text[start : key.start_mark.index]
        after = text[value.end_mark.index : end]
        if before.strip() or after.strip() or value.end_mark.line != key.start_mark.line:
            return None
        spans.append((start, end))
    for start, end in reversed(spans):
        text = text[:start] + text[end:]
    return text


def _insert(text: str, item_id: str, lines: list[str]) -> str | None:
    """`text` with `lines` added as the last keys of the item's block, every other character
    kept (comments, order, line ends). None when the item's block is not found."""
    node = _item_node(text, item_id)
    if node is None:
        return None
    last_key, last_value = node.value[-1]
    newline = "\r\n" if "\r\n" in text else "\n"
    indent = " " * last_key.start_mark.column
    block = "".join(f"{indent}{line}{newline}" for line in lines)
    end = last_value.end_mark
    if end.column == 0:  # a block scalar ends at the start of the next line
        return text[: end.index] + block + text[end.index :]
    cut = text.find("\n", end.index)
    if cut == -1:  # the file's last line has no line end
        return text + newline + block
    return text[: cut + 1] + block + text[cut + 1 :]


def _replace(path: Path, raw: bytes) -> None:
    """Atomic write: a temporary file next to the set file, then `os.replace`. When that
    fails the set file is untouched and the temporary file is removed."""
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def _not_written(why: str) -> HTTPException:
    return HTTPException(
        status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"The answer was not written: {why}"
    )


def _open_index(labelled: LabelledSet, name: str, item_id: str) -> int:
    """The position of the open disagreement `item_id`; 404 unknown, 409 not open."""
    index = next((n for n, i in enumerate(labelled.items) if i.id == item_id), None)
    if index is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail=f"no item {item_id!r} in eval set {name!r}"
        )
    if labelled.items[index] not in disagreements(labelled):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Item {item_id!r} of set {name!r} is not an open disagreement: it is"
            " derived, its cross-check agrees, or it is already verified.",
        )
    return index


def _write_answer(
    folder: Path, name: str, item_id: str, seen: str, answer: Answer, now: datetime
) -> dict[str, Any]:
    """Check the answer against the set file as it is now, then write it. The caller holds
    the lock. Every refusal leaves the file unchanged."""
    file = f"{SUITE}/{name}.yaml"
    raw, labelled = _read(folder, name)
    if seen != _version(raw):
        raise HTTPException(
            status.HTTP_412_PRECONDITION_FAILED,
            detail=f"The set file {file} changed since the page read it; reload the page.",
        )
    index = _open_index(labelled, name, item_id)
    value = answer.verified
    if not any(type(c) is type(value) and c == value for c in choices(name)):
        raise _not_written(
            f"{value!r} is not a label of set {name!r}; pick one of {choices(name)}."
        )
    lines = [f"verified: {_scalar(value)}", f"answered_at: '{now.isoformat()}'"]
    if answer.opened_at is not None:
        lines.append(f"opened_at: '{answer.opened_at.isoformat()}'")
    update = {"verified": value, "answered_at": now, "opened_at": answer.opened_at}
    items = list(labelled.items)
    items[index] = items[index].model_copy(update=update)
    wanted = labelled.model_copy(update={"items": items})
    keys = {line.split(":", 1)[0] for line in lines}
    cut = _cut_nulls(raw.decode("utf-8"), item_id, keys)
    new_raw = raw
    try:  # the cut text may no longer compose (an anchor cut away): the layout check's 422
        text = _insert(cut, item_id, lines) if cut is not None else None
        new_raw = text.encode("utf-8") if text is not None else raw
        written = _parse(new_raw, strict=True)
    except (ValueError, yaml.YAMLError):
        written = None
    if written != wanted:
        raise _not_written(
            f"the form cannot add it to item {item_id!r} in {file} as the file is laid out"
            " (the layout check). Tell the coordinator."
        )
    problems = check_set(wanted)
    if problems:
        raise _not_written(
            f"with it, set {name!r} would fail its check (check_set): {'; '.join(problems)}."
            " The set needs a change before this answer fits. Tell the coordinator."
        )
    try:
        _replace(folder / f"{name}.yaml", new_raw)
    except OSError:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"The answer was not written: {file} could not be replaced. It is unchanged.",
        ) from None
    return {
        "set": name,
        "id": item_id,
        "verified": value,
        "version": _version(new_raw),
        "answered_at": now.isoformat(),
    }


def _answers(folder: Path) -> list[dict[str, Any]]:
    """The answers the form wrote (the items with `answered_at`), oldest first."""
    given = [
        (item.answered_at, name, item)
        for name in SET_NAMES
        for item in _read(folder, name)[1].items
        if item.answered_at is not None
    ]
    return [
        {
            "set": name,
            "id": item.id,
            "verified": item.verified,
            "answered_at": at.isoformat(),
            "opened_at": item.opened_at.isoformat() if item.opened_at else None,
        }
        for at, name, item in sorted(given, key=lambda entry: entry[0])
    ]


def build_router(settings: Settings) -> APIRouter:
    """The form's routes, reading the sets directory of `settings`."""
    router = APIRouter(prefix="/api/eval", tags=["eval"])

    @router.get("/disagreements")
    def list_disagreements(_admin: Admin) -> list[dict[str, Any]]:
        """The open disagreements of the four E8 sets, in set order and file order."""
        return _open_items(_sets_dir(settings))

    @router.post("/disagreements/{set_name}/{item_id}")
    def answer_disagreement(
        set_name: str,
        item_id: str,
        answer: Answer,
        _admin: Admin,
        clock: Annotated[Clock, Depends(get_clock)],
        if_match: Annotated[str | None, Header(max_length=200)] = None,
    ) -> dict[str, Any]:
        """Write the user's label into the item's `verified` field, with its times."""
        folder = _sets_dir(settings)
        if set_name not in SET_NAMES:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, detail=f"no eval set {set_name!r} in suite {SUITE!r}"
            )
        seen = _etag(if_match)
        if seen is None:
            raise HTTPException(
                status.HTTP_428_PRECONDITION_REQUIRED, detail="the If-Match header is required"
            )
        with _write_lock:
            return _write_answer(folder, set_name, item_id, seen, answer, clock())

    @router.get("/sets")
    def list_sets(_admin: Admin) -> list[dict[str, Any]]:
        """MKC-616: each set summed up, so an empty form says why (nothing to answer)."""
        return _summary(_sets_dir(settings))

    @router.get("/sets/{set_name}/items")
    def list_set_items(set_name: str, _admin: Admin) -> list[dict[str, Any]]:
        """MKC-616: one set's items in file order, with the question the model is asked."""
        folder = _sets_dir(settings)
        if set_name not in SET_NAMES:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, detail=f"no eval set {set_name!r} in suite {SUITE!r}"
            )
        _raw, labelled = _read(folder, set_name)
        return [
            {"id": item.id, "split": item.split, "text": item.text, "label": item.label,
             "fact": item.fact, "origin": item.origin, "check": item.check,
             "verified": item.verified, "question": _question(set_name, item)}
            for item in labelled.items
        ]  # fmt: skip

    @router.get("/answers")
    def list_answers(_admin: Admin) -> list[dict[str, Any]]:
        """The answers given so far, oldest first (the hours are summed from these)."""
        return _answers(_sets_dir(settings))

    return router
