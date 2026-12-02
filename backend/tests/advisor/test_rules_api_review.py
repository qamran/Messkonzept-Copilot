"""MKC-37, coordinator ruling F (decision 110): "Send to review" over HTTP.

`POST /api/advisor/rules/{rule_id}/review` (admin, no body): a `machine_verified` row becomes
`needs_review`, with the signed-in admin and the time in `review_requested_by` and
`review_requested_at`; 409 for any other status, 404 for an unknown id, 401 and 403 as the
other rule routes. The row is then verified in the same form (`POST /api/advisor/rules/{id}`).
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from tests.advisor.test_rules_api import ADMIN_ID, RULES, admin, api, body, stored, user

__all__ = ["api"]

SEND = f"{RULES}/pv-ueberschuss/review"


def test_send_a_machine_verified_row_to_review(api: TestClient) -> None:
    before = datetime.now(UTC)

    response = api.post(SEND, headers=admin())

    assert response.status_code == 200
    row = response.json()
    assert row["status"] == "needs_review"
    assert row["review_requested_by"] == ADMIN_ID
    at = datetime.fromisoformat(row["review_requested_at"])
    assert before - timedelta(seconds=5) <= at <= datetime.now(UTC) + timedelta(seconds=5)
    assert row["verified_by"] is None
    assert stored(api, "pv-ueberschuss")["status"] == "needs_review"


def test_a_row_sent_to_review_is_verified_in_the_form(api: TestClient) -> None:
    api.post(SEND, headers=admin())
    raw = stored(api, "pv-ueberschuss")
    form = {k: raw[k] for k in ("title", "when", "lbs", "concept")}

    response = api.post(f"{RULES}/pv-ueberschuss", json=form, headers=admin())

    assert response.status_code == 200
    assert response.json()["status"] == "human_verified"
    assert response.json()["review_requested_by"] == ADMIN_ID


@pytest.mark.parametrize("rule_id", ["bezug", "pv-speicher-getrennt"])
def test_only_machine_verified_rows_are_sent(api: TestClient, rule_id: str) -> None:
    before = stored(api, rule_id)["status"]

    response = api.post(f"{RULES}/{rule_id}/review", headers=admin())

    assert response.status_code == 409
    assert stored(api, rule_id)["status"] == before


def test_send_unknown_rule_is_404(api: TestClient) -> None:
    assert api.post(f"{RULES}/no-such-rule/review", headers=admin()).status_code == 404


def test_send_needs_an_admin(api: TestClient) -> None:
    assert api.post(SEND).status_code == 401
    assert api.post(SEND, headers=user()).status_code == 403
    assert stored(api, "pv-ueberschuss")["status"] == "machine_verified"


def test_the_list_carries_the_binding_and_the_request(api: TestClient) -> None:
    rows = api.get(RULES, headers=admin()).json()

    assert all("concept_key" in r and "review_requested_by" in r for r in rows)
    assert body()["title"]
