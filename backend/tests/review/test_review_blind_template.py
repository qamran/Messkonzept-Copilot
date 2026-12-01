"""MKC-30.9 (the user's request, 01.12.2026): each blind card's label box opens with a template.

`GET /api/review/blind` gives each key a `template`, a `MesskonzeptDraft`-shaped label made
only from what the harness knows without a model (decision 89, the blind rule):

- `operator` and `number` from the key;
- `source.document`: the operator's latest edition (as the blind region route picks it);
- `source.page`: the page of the key's concept in that edition's segmentation (the region the
  card shows).

Nothing comes from a draft, an item, a drafted gold item or a model. The fields the user reads
off the drawing are `TODO:` placeholders, and a label that still holds one is refused (422),
so an untouched template is never saved as gold. A key with no document, or a concept the
document lacks, gets a template without `source`.
"""

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import GoldItem
from mkc.extraction.draft import MesskonzeptDraft
from mkc.extraction.segment import segment_berlin
from tests.extraction.diagrams import BERLIN
from tests.extraction.validation import draft
from tests.review.desk import BLIND, PRINTED_PDF, Desk, admin, client, entries

MARK = "TODO:"
KEY = f"{BERLIN}:3"
MISSING = f"{BERLIN}:99"
NO_DOCUMENT = "sachsennetze:2-1"
SENTINEL = "TEMPLATE-DRAFT-SENTINEL-41"


@pytest.fixture
def split(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "split.yaml"
    path.write_text(f"dev:\n- {KEY}\n- {MISSING}\ntest:\n- {NO_DOCUMENT}\n", "utf-8")
    monkeypatch.setenv("MKC_GOLD_SPLIT_FILE", str(path))
    return path


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def _listed(api: Any) -> dict[str, dict[str, Any]]:
    return {e["key"]: e for e in entries(api.get(BLIND, headers=admin()))}


def _page_of_concept_3() -> int:
    return next(r.page for r in segment_berlin(PRINTED_PDF) if r.number_hint == "3")


def test_an_unlabelled_key_gets_a_template_of_known_facts_only(
    sessions: sessionmaker[Session], split: Path
) -> None:
    desk = Desk(sessions)
    desk.pending(f"Konzept 3 {SENTINEL}", concept_key="3")  # a draft and its item, never shown
    with sessions.begin() as session:
        drafted = draft(desk.digest, title=SENTINEL)
        session.add(
            GoldItem(kind="concept", key=KEY, split="dev", blind=False, payload=drafted,
                     drafted_by="some/model")
        )  # fmt: skip
    api = client(desk.store)
    response = api.get(BLIND, headers=admin())
    assert SENTINEL not in response.text
    template = _listed(api)[KEY]["template"]
    MesskonzeptDraft.model_validate(template)  # the shape a label needs
    assert template["operator"] == BERLIN
    assert template["number"] == "3"
    assert template["source"] == {"document": desk.digest, "page": _page_of_concept_3()}
    assert template["title"].startswith(MARK)
    assert template["meters"] and all(m["label"].startswith(MARK) for m in template["meters"])
    assert template["lbs"] == [] and template["components"] == []
    assert template["applications"] == [] and template["footnotes"] == []
    known = {BERLIN, "3", desk.digest}
    free = [s for s in _strings(template) if s not in known and not s.startswith(MARK)]
    assert set(free) <= {"Bezug"}, f"template values from elsewhere: {free}"


def test_a_key_without_a_document_or_concept_gets_a_template_without_source(
    sessions: sessionmaker[Session], split: Path
) -> None:
    desk = Desk(sessions)
    listed = _listed(client(desk.store))
    for key, operator, number in ((NO_DOCUMENT, "sachsennetze", "2-1"),
                                  (MISSING, BERLIN, "99")):  # fmt: skip
        template = listed[key]["template"]
        assert template["operator"] == operator and template["number"] == number
        assert "source" not in template, key


def test_an_untouched_template_is_never_saved_as_gold(
    sessions: sessionmaker[Session], split: Path
) -> None:
    desk = Desk(sessions)
    api = client(desk.store)
    template = _listed(api)[KEY]["template"]
    titled = template | {"title": "Konzept 3"}
    filled = titled | {"meters": [m | {"label": "Z1"} for m in template["meters"]]}
    for label in (template, titled):
        response = api.post(f"{BLIND}/{KEY}", headers=admin(), json={"label": label})
        assert response.status_code == 422, response.text
        assert MARK in response.text
    with sessions() as session:
        stored = session.scalars(select(GoldItem).where(GoldItem.key == KEY)).all()
        assert all(row.payload is None for row in stored)
    response = api.post(f"{BLIND}/{KEY}", headers=admin(), json={"label": filled})
    assert response.status_code == 200, response.text
    listed = _listed(api)[KEY]
    assert listed["label"] == filled
