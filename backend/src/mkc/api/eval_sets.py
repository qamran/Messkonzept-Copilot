"""The eval sets form (MKC-355, decisions 149 to 151): admin only, used locally.

The user verifies the E8 labelled sets by answering only the disagreements
(`mkc.eval.e8_sets.disagreements`): the drafted items whose cross-check differs from their
label. The set files stay the source of truth (decision 124); an answer is written into the
item's `verified` field, with `answered_at` and `opened_at` next to it, in one atomic write.

- `GET /api/eval/disagreements`: the open items of the four sets, in `SET_NAMES` order and
  file order, each with its text, both labels, the question asked, the choices and the set
  file's `version`.
- `POST /api/eval/disagreements/{set}/{id}` with `If-Match: "<version>"` and
  `{"verified": <label>, "opened_at": <ISO datetime, optional>}`: 428 without the header, 412
  when the file changed, 404 for an unknown set or item, 409 for an item that is not open,
  422 for a value that is not a label of the set or an answer that would leave the set
  failing `check_set` (the file is unchanged).
- `GET /api/eval/answers`: the answers given, oldest first, read from the set files.

The directory is `MKC_EVAL_SETS_DIR` (empty: the repo's `eval/`). Where it is missing, as in
the image, every route answers 503 "not available here". 401 without a token, 403 without
the admin role.
"""

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

import yaml
from fastapi import APIRouter, Depends, HTTPException, status

from mkc.api.auth import User, require_admin
from mkc.config import Settings
from mkc.eval.e8_sets import (
    SET_NAMES,
    SETS_DIR,
    Item,
    Label,
    LabelledSet,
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


def get_clock() -> Clock:
    """The clock that stamps `answered_at` (tests override it)."""
    return lambda: datetime.now(UTC)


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


def _parse(raw: bytes) -> LabelledSet:
    data = yaml.safe_load(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("expected `set:` and `items:`")
    return LabelledSet.model_validate(data)


def _read(folder: Path, name: str) -> tuple[bytes, LabelledSet]:
    """One set file's bytes and its content; 503 when it is missing or cannot be read (the
    server log has the reason, the client gets the file's name)."""
    path = folder / f"{name}.yaml"
    try:
        raw = path.read_bytes()
    except OSError:
        raise _unavailable(f"{NOT_AVAILABLE} Missing file: {SUITE}/{name}.yaml.") from None
    try:
        labelled = _parse(raw)
    except ValueError:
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


def build_router(settings: Settings) -> APIRouter:
    """The form's routes, reading the sets directory of `settings`."""
    router = APIRouter(prefix="/api/eval", tags=["eval"])

    @router.get("/disagreements")
    def list_disagreements(_admin: Admin) -> list[dict[str, Any]]:
        """The open disagreements of the four E8 sets, in set order and file order."""
        return _open_items(_sets_dir(settings))

    return router
