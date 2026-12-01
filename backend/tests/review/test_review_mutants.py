"""MKC-29 mutation pass (test agent, 30.11.2026): tests that kill the survivors classed G.

Each test names the mutant it kills (`handoff/lane-a.md`, "Mutation pass (MKC-29)"). All are
green on the code at `0b0fb7d`.
"""

import io
import threading
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Draft, GoldItem, Item, Run
from mkc.models.types import ModelError
from tests.extraction.validation import OTHER_VALID, Z1, document, lbs, lbs_bullet, meter
from tests.review.desk import (
    ADMIN_ID,
    BLIND,
    ISSUER,
    ORIGIN,
    QUEUE,
    Desk,
    admin,
    client,
    decide,
    decision_path,
    entries,
    new_key,
    region_path,
    seen_hash,
    token,
)


def _rows(sessions: sessionmaker[Session]) -> list[Any]:
    from mkc.db.models import ReviewDecision

    with sessions() as session:
        return list(session.scalars(select(ReviewDecision).order_by(ReviewDecision.id)))


def _post(api: Any, draft_id: int, key: str, body: dict[str, Any], **headers: str) -> Any:
    """A decision POST; `If-Match` is the body hash the reviewer saw unless given (MKC-30)."""
    seen = {} if "If-Match" in headers else {"If-Match": f'"{seen_hash(draft_id, key)}"'}
    return api.post(
        decision_path(draft_id),
        headers=admin() | {"Idempotency-Key": key} | seen | headers,
        json=body,
    )


# --- the queue's checks --------------------------------------------------------------------


class Recorder:
    """A decision stub that records the text each seam got; `fail` in a state raises."""

    def __init__(self, fail: str | None = None) -> None:
        self.scored: list[str] = []
        self.guarded: list[str] = []
        self.fail = fail

    def score(self, question: str, rubric: Any, state: str) -> Any:
        if self.fail and self.fail in state:
            raise ModelError("the provider failed")
        self.scored.append(state)
        from types import SimpleNamespace

        return SimpleNamespace(score=1.0, probabilities={}, confidence=0.9)

    def decide(self, state: str, questions: dict[str, Any]) -> Any:
        from types import SimpleNamespace

        self.guarded.append(state)
        nouls = {qid: SimpleNamespace(probability=0.01) for qid in questions}
        return SimpleNamespace(nouls=nouls, choices={}, scores={}, model_id="stub")


def test_the_guard_reads_the_region_and_the_priority_the_draft_and_region(
    sessions: sessionmaker[Session],
) -> None:
    """R2 (the whole page instead of the region) and R4 (the priority without the region's
    text). The sidebar `Seite/Umfang` (x 461) is outside the region (x1 455)."""
    desk = Desk(sessions)
    desk.pending("Konzept 3")
    stub = Recorder()
    entries(client(desk.store, stub).get(QUEUE, headers=admin()))
    [guarded] = stub.guarded
    assert "Anwendung:" in guarded and "Seite/Umfang" not in guarded
    [scored] = stub.scored
    assert "Anwendung:" in scored and '"title": "Konzept 3"' in scored


def test_the_queue_shows_the_warnings(sessions: sessionmaker[Session]) -> None:
    """R15b: two meters at the grid connection are a `root_count` warning (decision 93)."""
    desk = Desk(sessions)
    two_roots = desk.body("Konzept 3", meters=[Z1, meter("Z2", "Erzeugung", ["Einspeisung"], None)])
    desk.pending("Konzept 3", body=two_roots)
    [entry] = entries(client(desk.store, None).get(QUEUE, headers=admin()))
    assert "root_count" in [w["code"] for w in entry["warnings"]], entry


def test_an_entry_without_a_priority_comes_last(sessions: sessionmaker[Session]) -> None:
    """R19: the priority check failed for one draft; the others come first."""
    desk = Desk(sessions)
    failed, _ = desk.pending("Konzept FAIL")
    rest = [desk.pending(f"Konzept {n}")[0] for n in "AB"]
    queue = entries(client(desk.store, Recorder(fail="FAIL")).get(QUEUE, headers=admin()))
    assert [int(e["draft_id"]) for e in queue] == [*rest, failed]
    assert queue[-1]["priority"] is None and "priority" in queue[-1]["unchecked"]


def test_the_queue_checks_a_draft_without_a_code_with_no_model(
    sessions: sessionmaker[Session],
) -> None:
    """O1 and O2: `check_draft` never runs the LBS inference (no model client here)."""
    desk = Desk(sessions)
    desk.pending("Konzept 3", body=desk.body("Konzept 3", lbs=[]))
    [entry] = entries(client(desk.store, None).get(QUEUE, headers=admin()))
    assert "validation" not in entry["unchecked"], entry


# --- the region ------------------------------------------------------------------------------


def test_the_region_respects_the_dpi_cap(
    sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    """R32: `MKC_RENDER_MAX_DPI` caps the review image too (150 dpi otherwise)."""
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    api = client(desk.store)
    full = Image.open(io.BytesIO(api.get(region_path(draft_id), headers=admin()).content))
    monkeypatch.setenv("MKC_RENDER_MAX_DPI", "72")
    capped = api.get(region_path(draft_id), headers=admin())
    assert capped.status_code == 200
    width = Image.open(io.BytesIO(capped.content)).size[0]
    assert width < full.size[0] and abs(width - 395) <= 2, (width, full.size)


def test_a_task_without_a_bbox_shows_its_whole_last_page(sessions: sessionmaker[Session]) -> None:
    """R34: the page box of the document's last page (5 of 5)."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    with sessions.begin() as session:
        session.execute(update(Item).where(Item.id == item_id).values(task={"page": 5}))
    response = client(desk.store).get(region_path(draft_id), headers=admin())
    assert response.status_code == 200, response.text
    width, height = Image.open(io.BytesIO(response.content)).size
    assert abs(width / height - 595 / 842) < 0.01


def test_the_blind_region_comes_from_the_latest_edition(sessions: sessionmaker[Session]) -> None:
    """R28: two editions; the region is the newer one's."""
    from mkc.extraction.fetch import document_by_hash
    from mkc.extraction.render import render_region
    from mkc.extraction.segment import segment_document

    old = Desk(sessions)
    new_pdf = document(pv_extra=[lbs_bullet(), "Neue Fassung 2026"])
    new = Desk(sessions, pdf=new_pdf, store=old.store, edition=2)
    with sessions() as session:
        doc = document_by_hash(session, new.digest)
        assert doc is not None
        region = next(r for r in segment_document(doc, store=old.store) if r.number_hint == "3")
    expected = render_region(new_pdf, region.page, region.bbox, 150).png
    response = client(old.store).get(f"{BLIND}/stromnetz-berlin:3/region", headers=admin())
    assert response.status_code == 200, response.text
    assert response.content == expected


# --- the blind list --------------------------------------------------------------------------


def test_the_blind_list_joins_the_split_file_and_the_gold_table(
    sessions: sessionmaker[Session], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R20 (no split file), R21 (no gold keys) and R23 (not in natural order)."""
    split = tmp_path / "split.yaml"
    split.write_text("dev:\n- op:10\ntest:\n- op:2\n", "utf-8")
    monkeypatch.setenv("MKC_GOLD_SPLIT_FILE", str(split))
    with sessions.begin() as session:
        session.add(GoldItem(kind="concept", key="op:1", split="dev", blind=True, payload=None))
    listed = entries(client().get(BLIND, headers=admin()))
    assert [(e["key"], e["split"]) for e in listed] == [
        ("op:1", "dev"), ("op:2", "test"), ("op:10", "dev"),
    ]  # fmt: skip


# --- the decision request --------------------------------------------------------------------


def test_the_decision_request_is_strict(sessions: sessionmaker[Session]) -> None:
    """R35 (an unknown field), R36 and R46 (over 2,000 characters), R39 (a blank key), R47
    (a key over 200 characters); none decides anything; then a valid request does."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    api = client(desk.store)
    long = "x" * 2001
    refused = [
        (new_key(), {"action": "approve", "comment": "unknown field"}),
        (new_key(), {"action": "reject", "reason": long}),
        (new_key(), {"action": "approve", "override": True, "override_reason": long}),
        ("   ", {"action": "approve"}),
        ("k" * 201, {"action": "approve"}),
    ]
    for key, body in refused:
        response = _post(api, draft_id, key, body)
        assert response.status_code in {422, 428}, (key[:5], body, response.status_code)
        assert desk.item_state(item_id) == "pending_approval"
    assert _post(api, draft_id, new_key(), {"action": "approve"}).status_code == 200


def test_a_padded_key_is_the_same_key(sessions: sessionmaker[Session]) -> None:
    """R40: the key is trimmed, so a retry with stray spaces is a replay."""
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    api = client(desk.store)
    key = new_key()
    first = _post(api, draft_id, f"  {key} ", {"action": "approve"})
    again = _post(api, draft_id, key, {"action": "approve"})
    assert first.status_code == again.status_code == 200
    assert again.json() == first.json()
    assert len(_rows(sessions)) == 1


def test_a_weak_if_match_is_read(sessions: sessionmaker[Session]) -> None:
    """R37: `If-Match: W/"<hash>"` names the same body hash."""
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    api = client(desk.store)
    [entry] = entries(api.get(QUEUE, headers=admin()))
    stale = _post(api, draft_id, new_key(), {"action": "approve"}, **{"If-Match": 'W/"0000"'})
    assert stale.status_code == 409
    weak = f'W/"{entry["body_hash"]}"'
    assert (
        _post(api, draft_id, new_key(), {"action": "approve"}, **{"If-Match": weak}).status_code
        == 200
    )


def test_a_missing_document_decides_nothing(sessions: sessionmaker[Session]) -> None:
    """R41: without the PDF the code-only check can't run: 503, the item stays pending."""
    from tests.extraction.conftest import MemoryStore

    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3")
    response = decide(client(MemoryStore()), draft_id, action="approve")
    assert response.status_code == 503, response.text
    assert desk.item_state(item_id) == "pending_approval"
    assert decide(client(desk.store), draft_id, action="approve").status_code == 200


def test_the_browser_may_send_if_match() -> None:
    """A1: the CORS preflight allows `If-Match`."""
    from fastapi.testclient import TestClient

    from mkc.api.app import create_app
    from mkc.config import Settings

    settings = Settings(
        clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN], cors_origins=[ORIGIN]
    )
    response = TestClient(create_app(settings, key_resolver=lambda _t: None)).options(
        decision_path(1),
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "idempotency-key,if-match",
        },
    )
    assert response.status_code == 200, response.text


# --- the decision itself ---------------------------------------------------------------------


def test_a_reject_is_never_refused_for_validation_errors(sessions: sessionmaker[Session]) -> None:
    """D26: a reject needs only its reason, whatever `validate_draft` finds."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending(
        "Konzept 3", body=desk.body("Konzept 3", lbs=[lbs(OTHER_VALID)])
    )
    response = decide(client(desk.store), draft_id, action="reject", reason="wrong code")
    assert response.status_code == 200, response.text
    assert desk.item_state(item_id) == "rejected"


def test_an_approve_ignores_an_edited_body(sessions: sessionmaker[Session]) -> None:
    """D27 and D29: approve keeps the saved body, and the answer's hash is that body's."""
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    api = client(desk.store)
    [entry] = entries(api.get(QUEUE, headers=admin()))
    before = desk.draft_body(draft_id)
    response = decide(api, draft_id, action="approve", edited=desk.body("Konzept 3 (sneaked)"))
    assert response.status_code == 200, response.text
    assert desk.draft_body(draft_id) == before
    assert response.json()["body_hash"] == entry["body_hash"]


def test_the_stored_decision_row(sessions: sessionmaker[Session]) -> None:
    """D14 (an override reason kept without an override) and D28 (the stored status)."""
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    response = decide(client(desk.store), draft_id, action="approve", override_reason="unused")
    assert response.status_code == 200, response.text
    [row] = _rows(sessions)
    assert row.override_reason is None
    assert row.status_code == 200


def test_another_reviewer_replaying_a_key_gets_the_answer(sessions: sessionmaker[Session]) -> None:
    """D24: the reviewer is not part of the request; the same key is a replay."""
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    api = client(desk.store)
    key = new_key()
    first = _post(api, draft_id, key, {"action": "approve"})
    other = {
        "Authorization": f"Bearer {token(sub='user_admin_2')}",
        "Idempotency-Key": key,
        "If-Match": f'"{seen_hash(draft_id, key)}"',
    }
    again = api.post(decision_path(draft_id), headers=other, json={"action": "approve"})
    assert first.status_code == again.status_code == 200
    assert again.json() == first.json()
    [row] = _rows(sessions)
    assert row.decided_by == ADMIN_ID


def test_the_superseded_items_run_is_settled(sessions: sessionmaker[Session]) -> None:
    """D15: the older item's run (another run) is settled too: it ends `done`."""
    desk = Desk(sessions)
    draft_id, older = desk.pending("Konzept 3", concept_key="3")
    desk.take_over("3", "Konzept 3 (second read)")
    assert decide(client(desk.store), draft_id, action="approve").status_code == 200
    assert desk.item_state(older) == "rejected"
    with sessions() as session:
        assert session.get_one(Run, desk.run_id).state == "done"


def test_a_decision_reads_the_body_a_waiting_save_wrote(sessions: sessionmaker[Session]) -> None:
    """D1: the decision takes the draft row `FOR UPDATE` before it reads the body, so a save
    that held the row and changed the body makes the reviewer's `If-Match` stale (409). Read
    without the lock, the old body would pass and the new one be approved."""
    desk = Desk(sessions)
    draft_id, item_id = desk.pending("Konzept 3", concept_key="3")
    api = client(desk.store)
    [entry] = entries(api.get(QUEUE, headers=admin()))
    answer: dict[str, Any] = {}

    def post() -> None:
        answer["response"] = _post(
            api,
            draft_id,
            new_key(),
            {"action": "approve"},
            **{"If-Match": f'"{entry["body_hash"]}"'},
        )

    save = sessions()
    worker = threading.Thread(target=post, daemon=True)
    try:
        save.execute(select(Draft.id).where(Draft.id == draft_id).with_for_update())
        save.execute(
            update(Draft).where(Draft.id == draft_id).values(body=desk.body("Konzept 3 (saved)"))
        )
        worker.start()
        worker.join(timeout=2.0)
        save.commit()
    finally:
        save.close()
    worker.join(timeout=30.0)
    assert not worker.is_alive()
    assert answer["response"].status_code == 409, answer["response"].text
    assert desk.item_state(item_id) == "pending_approval"
