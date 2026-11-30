"""MKC-29 success criterion: blind mode hides the draft and saves the user's labels as gold
(MKC-24's `gold_item`, decision 89; design 11.1: the user labels from scratch, without seeing
any draft).

- `GET /api/review/blind`: the keys to label blind (`key`, `split`, `label`), with no draft
  value, no drafter and no LBS code of the drafted item anywhere in the bytes.
- `POST /api/review/blind/{key}` `{label}`: the label, a `MesskonzeptDraft` that is facts only
  (decision 89 (4)), stored as the key's blind item (`blind` true, no drafter), verified by
  the signed-in admin (the token's `sub`, assumption 7). The drafted item is not touched.
"""

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import GoldItem
from tests.extraction.validation import CODE, draft
from tests.review.desk import ADMIN_ID, BLIND, admin, client, entries

KEY = "stromnetz-berlin:3.2"
DRAFTED_ONLY = "stromnetz-berlin:4"
SENTINEL = "GOLD-DRAFT-SENTINEL-77"
DRAFTER = "anthropic/claude-haiku-5.5"
DOC = "a" * 64


def _seed(sessions: sessionmaker[Session]) -> None:
    """Key 3.2: the drafted item (a sentinel title, the code 133) and its blind item, not
    labelled yet. Key 4: a drafted item only, on the test side."""
    with sessions.begin() as session:
        session.add_all(
            [
                GoldItem(kind="concept", key=KEY, split="dev", blind=False, drafted_by=DRAFTER,
                         payload=draft(DOC, title=f"Konzept 3.2 {SENTINEL}")),
                GoldItem(kind="concept", key=KEY, split="dev", blind=True, payload=None),
                GoldItem(kind="concept", key=DRAFTED_ONLY, split="test", blind=False,
                         drafted_by=DRAFTER, payload=draft(DOC, title=f"Konzept 4 {SENTINEL}")),
            ]
        )  # fmt: skip


def _label(title: str = "Meine Beschriftung 3.2") -> dict[str, Any]:
    return draft(DOC, title=title, codes=[])


def _row(sessions: sessionmaker[Session], key: str, blind: bool) -> GoldItem | None:
    with sessions() as session:
        return session.scalars(
            select(GoldItem).where(GoldItem.key == key, GoldItem.blind.is_(blind))
        ).first()


def _blind_rows(sessions: sessionmaker[Session], key: str) -> int:
    with sessions() as session:
        rows = session.scalars(
            select(GoldItem).where(GoldItem.key == key, GoldItem.blind.is_(True))
        ).all()
        return len(rows)


def _post(api: Any, key: str, label: Any) -> Any:
    return api.post(f"{BLIND}/{key}", headers=admin(), json={"label": label})


def test_blind_mode_hides_the_draft(sessions: sessionmaker[Session]) -> None:
    _seed(sessions)
    response = client().get(BLIND, headers=admin())
    listed = {e["key"]: e for e in entries(response)}
    assert KEY in listed, listed
    assert listed[KEY]["split"] == "dev"
    assert listed[KEY]["label"] is None
    raw = response.text
    for secret in (SENTINEL, CODE, DRAFTER):
        assert secret not in raw, f"blind mode shows {secret!r}"


def test_blind_labels_are_saved_as_gold(sessions: sessionmaker[Session]) -> None:
    _seed(sessions)
    api = client()
    label = _label()
    response = _post(api, KEY, label)
    assert response.status_code == 200, response.text
    blind = _row(sessions, KEY, blind=True)
    assert blind is not None
    assert blind.payload == label
    assert blind.verified_by == ADMIN_ID
    assert blind.drafted_by is None
    drafted = _row(sessions, KEY, blind=False)
    assert drafted is not None and SENTINEL in drafted.payload["title"]
    assert drafted.verified_by is None, "the drafted item is not verified by a blind label"
    assert _post(api, KEY, label).status_code == 200
    assert _blind_rows(sessions, KEY) == 1
    listed = {e["key"]: e for e in entries(api.get(BLIND, headers=admin()))}
    assert listed[KEY]["label"] == label


def test_a_blind_label_must_be_a_draft_and_facts_only(sessions: sessionmaker[Session]) -> None:
    _seed(sessions)
    api = client()
    not_a_draft = _label() | {"meters": []}
    an_image = _label("data:image/png;base64,iVBORw0KGgoAAAANSUhEUg")
    for label in (not_a_draft, an_image, None):
        assert _post(api, KEY, label).status_code == 422, label
        blind = _row(sessions, KEY, blind=True)
        assert blind is not None and blind.payload is None
    assert _post(api, KEY, _label()).status_code == 200


def test_a_key_with_a_drafted_item_gets_its_blind_item(sessions: sessionmaker[Session]) -> None:
    """As the blind export does (decision 89 (2)): the blind item takes the drafted item's
    side; the drafted item stays as it was (assumption 8)."""
    _seed(sessions)
    response = _post(client(), DRAFTED_ONLY, _label("Meine Beschriftung 4"))
    assert response.status_code == 200, response.text
    blind = _row(sessions, DRAFTED_ONLY, blind=True)
    assert blind is not None
    assert (blind.split, blind.drafted_by, blind.verified_by) == ("test", None, ADMIN_ID)
    assert _blind_rows(sessions, DRAFTED_ONLY) == 1


def test_a_key_without_any_item_takes_its_side_from_the_split_setting(
    sessions: sessionmaker[Session], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The 5 pinned keys have no draft: the blind item's side comes from the split file the
    setting `MKC_GOLD_SPLIT_FILE` names (the image's copy, assumption 9). A key in neither
    the table nor the file is refused and nothing is stored."""
    split = tmp_path / "split.yaml"
    split.write_text("dev:\n- stromnetz-berlin:9.9\ntest:\n- stromnetz-berlin:8.8\n", "utf-8")
    monkeypatch.setenv("MKC_GOLD_SPLIT_FILE", str(split))
    api = client()
    assert _post(api, "stromnetz-berlin:7.7", _label("Unbekannt")).status_code in {404, 422}
    assert _blind_rows(sessions, "stromnetz-berlin:7.7") == 0
    response = _post(api, "stromnetz-berlin:8.8", _label("Meine Beschriftung 8.8"))
    assert response.status_code == 200, response.text
    blind = _row(sessions, "stromnetz-berlin:8.8", blind=True)
    assert blind is not None and blind.split == "test"
