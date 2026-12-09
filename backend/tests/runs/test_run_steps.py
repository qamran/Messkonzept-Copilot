"""MKC-618 (the user, 09.12.2026: "which call was made, what prompt was sent, what was
received back"): a concept's steps with their content, read from the item's checkpoints
(`turn` rows) in our own database. The run log and Langfuse stay content-free (decision 59);
admins see the content in the app (decision 292).

- `GET /api/runs/{run}/items/{item}/steps`: `concept_key`, `task` (the task message the model
  was sent), `prompt_version` and `prompt_id` (from the item's model rows), and `steps`, one
  per turn by number: `step`, `text` (the model's reply), `calls` (`id`, `name`, `args`),
  `results` (`tool_call_id`, `name`, `ok`, `result` inline or null, `result_ref` with `ref` and
  `bytes` or null) and `cost_eur`. 404 for an item of another run.
- `GET /api/runs/{run}/items/{item}/results/{digest}`: a large result kept by ref, as JSON,
  only when one of the item's turns names it; else 404.
- `GET /api/runs/{run}/items/{item}/images/{digest}`: a rendered image, `image/png`, only when
  one of the item's turns names it; else 404. `nosniff`, private cache.
Every route is admin only.
"""

import hashlib
import json
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mkc.api import review
from mkc.db.models import Item, RunLog, Turn
from mkc.harness.blobs import DbBlobStore
from tests.extraction.conftest import MemoryStore
from tests.runs.desk import add_run, admin, client, member

PNG = b"\x89PNG\r\n\x1a\nfake"
BIG = {"ok": True, "data": {"text": "x" * 50}, "error": None}


def _setup(sessions: sessionmaker[Session]) -> tuple[int, int, str, str, MemoryStore]:
    store = MemoryStore()
    image = store.put(PNG)
    run_id = add_run(sessions, "failed", "approved")
    with sessions.begin() as session:
        item_id, other = session.scalars(
            select(Item.id).where(Item.run_id == run_id).order_by(Item.id)
        ).all()
        session.get(Item, item_id).task = {"concept_key": "1", "page": 6}  # type: ignore[union-attr]
        big = DbBlobStore(session).put(json.dumps(BIG).encode())
        session.add_all([
            Turn(item_id=item_id, number=1, cost_eur=Decimal("0.01"),
                 assistant={"role": "assistant", "content": "Reading the region.",
                            "tool_calls": [{"id": "c1", "name": "render_region",
                                            "args": {"page": 6, "dpi": 200}}]},
                 tool_results=[{"tool_call_id": "c1", "name": "render_region",
                                "result": {"ok": True, "data": {"image_ref": image},
                                           "error": None}}]),
            Turn(item_id=item_id, number=2, cost_eur=Decimal("0.02"),
                 assistant={"role": "assistant", "content": "",
                            "tool_calls": [{"id": "c2", "name": "extract_text",
                                            "args": {"page": 6}}]},
                 tool_results=[{"tool_call_id": "c2", "name": "extract_text",
                                "result_ref": {"ref": big, "bytes": 70, "ok": False}}]),
            RunLog(run_id=run_id, item_id=item_id, step=1, kind="model", name="m", ok=True,
                   detail={"role": "extract_vision", "prompt_version": "extract_system.v1"}),
            RunLog(run_id=run_id, item_id=other, step=1, kind="model", name="m", ok=True),
        ])  # fmt: skip
    return run_id, item_id, image, big, store


def _api(store: MemoryStore) -> TestClient:
    api = client()
    api.app.dependency_overrides[review.get_blob_store] = lambda: store  # type: ignore[attr-defined]
    return api


def _digest(ref: str) -> str:
    return ref.removeprefix("blob:sha256:")


def test_steps_carry_the_task_prompt_reply_calls_and_results(
    sessions: sessionmaker[Session],
) -> None:
    run_id, item_id, image, big, store = _setup(sessions)
    body: dict[str, Any] = (
        _api(store).get(f"/api/runs/{run_id}/items/{item_id}/steps", headers=admin()).json()
    )
    assert body["concept_key"] == "1"
    assert '"page":6' in body["task"].replace(" ", "")
    assert (body["prompt_version"], body["prompt_id"]) == ("extract_system.v1", "extract_system")
    first, second = body["steps"]
    assert (first["step"], first["text"]) == (1, "Reading the region.")
    assert first["calls"] == [
        {"id": "c1", "name": "render_region", "args": {"page": 6, "dpi": 200}}
    ]
    assert first["results"][0]["result"]["data"]["image_ref"] == image
    assert first["results"][0]["ok"] is True and first["results"][0]["result_ref"] is None
    assert Decimal(first["cost_eur"]) == Decimal("0.01")
    kept = second["results"][0]
    assert kept["result"] is None and kept["ok"] is False
    assert kept["result_ref"] == {"ref": big, "bytes": 70}


def test_a_kept_result_and_an_image_load_on_demand(sessions: sessionmaker[Session]) -> None:
    run_id, item_id, image, big, store = _setup(sessions)
    api = _api(store)
    base = f"/api/runs/{run_id}/items/{item_id}"
    result = api.get(f"{base}/results/{_digest(big)}", headers=admin())
    assert result.status_code == 200 and result.json() == BIG
    png = api.get(f"{base}/images/{_digest(image)}", headers=admin())
    assert png.status_code == 200 and png.content == PNG
    assert png.headers["content-type"] == "image/png"
    assert png.headers["x-content-type-options"] == "nosniff"
    assert "private" in png.headers["cache-control"]


def test_only_refs_the_items_turns_name_are_served(sessions: sessionmaker[Session]) -> None:
    run_id, item_id, _image, _big, store = _setup(sessions)
    stranger = store.put(b"\x89PNG other")
    api = _api(store)
    base = f"/api/runs/{run_id}/items/{item_id}"
    assert api.get(f"{base}/images/{_digest(stranger)}", headers=admin()).status_code == 404
    assert api.get(f"{base}/results/{hashlib.sha256(b'x').hexdigest()}",
                   headers=admin()).status_code == 404  # fmt: skip
    assert api.get(f"{base}/images/not-hex", headers=admin()).status_code == 404


def test_an_item_of_another_run_is_404_and_members_are_refused(
    sessions: sessionmaker[Session],
) -> None:
    run_id, item_id, _image, _big, store = _setup(sessions)
    api = _api(store)
    assert api.get(f"/api/runs/{run_id + 999}/items/{item_id}/steps",
                   headers=admin()).status_code == 404  # fmt: skip
    assert api.get(f"/api/runs/{run_id}/items/{item_id}/steps",
                   headers=member()).status_code == 403  # fmt: skip
