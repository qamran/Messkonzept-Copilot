"""MKC-30.11 (the user's ruling, 01.12.2026): the user verifies drafted gold items in the review
page instead of `mkc gold export` → edit JSON → `mkc gold import --verified-by`.

- `GET /api/review/gold` (admin): the drafted gold items (`kind` concept, `blind` false),
  unverified first, then verified, each with `key`, `split`, `drafted_by`, `verified_by`,
  `payload` and `version` (the payload's `body_hash`). Never a blind row, never the
  extractor's drafts.
- `POST /api/review/gold/{key}` (admin) `{payload}` with `If-Match: "<version>"`: 428 without,
  412 when the item changed since it was read; 422 for a label the blind route would refuse
  (with the field's `loc`, facts only, no `TODO:`). On success the payload is stored,
  `verified_by` is the admin's id and `drafted_by` stays (the import path); the key's blind row
  is not touched.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import GoldItem
from mkc.harness.drafts import body_hash
from tests.extraction.validation import draft
from tests.review.desk import ADMIN_ID, Desk, admin, client, entries, token

GOLD = "/api/review/gold"
DRAFTER = "anthropic/claude-haiku-5.5"
DOC = "a" * 64
UNVERIFIED = ["stromnetz-berlin:2", "stromnetz-berlin:10", "stromnetz-berlin:3.2"]
VERIFIED = "stromnetz-berlin:1"
EXTRACTOR_SENTINEL = "EXTRACTOR-DRAFT-SENTINEL-19"
BLIND_LABEL = "Meine blinde Beschriftung"


def _payload(key: str, title: str | None = None) -> dict[str, Any]:
    return draft(DOC, title=title or f"Gold draft {key}", codes=[])


def _seed(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        for key in UNVERIFIED:
            session.add(GoldItem(kind="concept", key=key, split="test", blind=False,
                                 drafted_by=DRAFTER, payload=_payload(key)))  # fmt: skip
        verified = _payload(VERIFIED)
        session.add(GoldItem(kind="concept", key=VERIFIED, split="dev", blind=False,
                             drafted_by=DRAFTER, verified_by="user_x",
                             payload=verified))  # fmt: skip
        label = _payload("blind", BLIND_LABEL)
        session.add(GoldItem(kind="concept", key="stromnetz-berlin:2", split="test", blind=True,
                             payload=label, verified_by=ADMIN_ID))  # fmt: skip


def _row(sessions: sessionmaker[Session], key: str, blind: bool) -> GoldItem:
    with sessions() as session:
        row = session.scalars(
            select(GoldItem).where(GoldItem.key == key, GoldItem.blind.is_(blind))
        ).one()
        session.expunge(row)
        return row


def _verify(api: Any, key: str, payload: Any, version: str | None) -> Any:
    headers = admin()
    if version is not None:
        headers["If-Match"] = f'"{version}"'
    return api.post(f"{GOLD}/{key}", headers=headers, json={"payload": payload})


def test_the_list_shows_drafted_gold_unverified_first(sessions: sessionmaker[Session]) -> None:
    _seed(sessions)
    desk = Desk(sessions)
    desk.pending(f"Konzept 3 {EXTRACTOR_SENTINEL}", concept_key="3")  # the extractor's draft
    response = client(desk.store).get(GOLD, headers=admin())
    listed = entries(response)
    assert [e["key"] for e in listed] == [*sorted(UNVERIFIED, key=_natural), VERIFIED]
    first = listed[0]
    assert first["split"] == "test" and first["drafted_by"] == DRAFTER
    assert first["verified_by"] is None
    assert first["payload"] == _payload(first["key"])
    assert first["version"] == body_hash(first["payload"])
    assert listed[-1]["verified_by"] == "user_x"
    assert EXTRACTOR_SENTINEL not in response.text
    assert BLIND_LABEL not in response.text, "a blind label is never listed here"


def _natural(key: str) -> list[Any]:
    return [int(p) for p in key.partition(":")[2].split(".")]


def test_verify_stores_the_payload_and_keeps_the_drafter(sessions: sessionmaker[Session]) -> None:
    _seed(sessions)
    api = client()
    key = UNVERIFIED[0]
    before = _row(sessions, key, blind=False)
    blind_before = _row(sessions, key, blind=True)
    edited = _payload(key, "Korrigierter Titel")
    response = _verify(api, key, edited, body_hash(before.payload))
    assert response.status_code == 200, response.text
    after = _row(sessions, key, blind=False)
    assert after.payload == edited
    assert after.verified_by == ADMIN_ID
    assert after.drafted_by == DRAFTER
    blind_after = _row(sessions, key, blind=True)
    assert (blind_after.payload, blind_after.verified_by) == (
        blind_before.payload,
        blind_before.verified_by,
    )
    listed = entries(api.get(GOLD, headers=admin()))
    assert [e["key"] for e in listed][-2:] == [VERIFIED, key], "verified items come last"
    assert listed[-1]["verified_by"] == ADMIN_ID


def test_a_stale_or_missing_version_is_refused(sessions: sessionmaker[Session]) -> None:
    _seed(sessions)
    api = client()
    key = UNVERIFIED[1]
    version = body_hash(_row(sessions, key, blind=False).payload)
    assert _verify(api, key, _payload(key, "Ohne Version"), None).status_code == 428
    assert _verify(api, key, _payload(key, "Erster Tab"), version).status_code == 200
    second = _verify(api, key, _payload(key, "Zweiter Tab"), version)
    assert second.status_code == 412, second.text
    assert _row(sessions, key, blind=False).payload["title"] == "Erster Tab"


def test_a_bad_payload_is_refused_per_field(sessions: sessionmaker[Session]) -> None:
    _seed(sessions)
    api = client()
    key = UNVERIFIED[2]
    row = _row(sessions, key, blind=False)
    version = body_hash(row.payload)
    no_meters = _payload(key) | {"meters": []}
    response = _verify(api, key, no_meters, version)
    assert response.status_code == 422
    assert any(d["loc"][:3] == ["body", "payload", "meters"] for d in response.json()["detail"])
    placeholder = _payload(key, "TODO: the title as printed")
    response = _verify(api, key, placeholder, version)
    assert response.status_code == 422 and "TODO:" in response.text
    image = _payload(key, "data:image/png;base64,iVBORw0KGgoAAAANSUhEUg")
    assert _verify(api, key, image, version).status_code == 422
    after = _row(sessions, key, blind=False)
    assert after.payload == row.payload and after.verified_by is None


def test_unknown_keys_and_blind_only_keys_are_404(sessions: sessionmaker[Session]) -> None:
    _seed(sessions)
    with sessions.begin() as session:
        session.add(GoldItem(kind="concept", key="stromnetz-berlin:7", split="dev", blind=True,
                             payload=None))  # fmt: skip
    api = client()
    for key in ("stromnetz-berlin:99", "stromnetz-berlin:7"):
        assert _verify(api, key, _payload(key), "0" * 64).status_code == 404
    assert _row(sessions, "stromnetz-berlin:7", blind=True).payload is None


def test_gold_check_is_admin_only(sessions: sessionmaker[Session]) -> None:
    _seed(sessions)
    api = client()
    member = {"Authorization": f"Bearer {token('member')}"}
    assert api.get(GOLD, headers=member).status_code == 403
    assert api.get(GOLD).status_code == 401
    key = UNVERIFIED[0]
    response = api.post(f"{GOLD}/{key}", headers=member | {"If-Match": '"x"'},
                        json={"payload": _payload(key)})  # fmt: skip
    assert response.status_code == 403
