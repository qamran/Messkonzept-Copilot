"""MKC-595.14 (issue #609), success criterion 3: a forbidden change is refused with a reason
and stores nothing.

Pinned (test agent): the checks run on the server. A refused `PUT` or `POST .../reset` is a
422 whose `detail` is a string naming the reason (Pydantic's own 422 for a missing or blank
`reason`, a bad provider or an extra field may carry its list `detail`), and the table
`model_setting` and the history stay as they were. A non-admin gets 403 on every write route.

The reasons, one test each:
- no price: the model has no `models.yaml` price and none was entered (`detail` names "price");
- `-contributor`: never, even with a price (`detail` names "contributor");
- a judge role (`judge`, `e3_judge`, `e7_judge`, `rule_check`, `gold_draft`) that would share
  a model family (`mkc.gold.draft.model_family`) with a role it judges, either way round:
  pinned pairs `gold_draft`/`extract_vision` (decision 88), `rule_check`/`rule_draft`
  (decision 108), `e7_judge`/`explain` (decision 154) (`detail` names "family");
- an edit of a fixed prompt part (`detail` names "fixed");
- a missing or blank reason.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import URL

from tests.models_admin.helpers import BASE, admin, api, fixed_parts, prompt_entry, rows, user

__all__ = ["api"]

PRICE = {"input": 0.2, "output": 0.8, "source": "entered"}


def refused(
    api: TestClient, database_env: URL, method: str, path: str, body: dict[str, Any]
) -> Any:
    """Send the change and check that it stored nothing; return the response."""
    before = rows(database_env)
    history = api.get(f"{path.removesuffix('/reset')}/history", headers=admin()).json()
    response = api.request(method, path, json=body, headers=admin())
    assert rows(database_env) == before
    assert api.get(f"{path.removesuffix('/reset')}/history", headers=admin()).json() == history
    return response


def reason_of(response: Any) -> str:
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert isinstance(detail, str), detail
    return detail.lower()


def test_a_model_without_any_price_is_refused(api: TestClient, database_env: URL) -> None:
    response = refused(
        api, database_env, "PUT", f"{BASE}/roles/explain",
        {"provider": "openrouter", "model": "mistralai/mistral-small-9", "reason": "try"},
    )  # fmt: skip
    assert "price" in reason_of(response)


def test_a_contributor_model_is_refused_even_with_a_price(
    api: TestClient, database_env: URL
) -> None:
    response = refused(
        api, database_env, "PUT", f"{BASE}/roles/facts",
        {"provider": "meta", "model": "muse-spark-1.3-contributor", "price": PRICE,
         "reason": "free tier"},
    )  # fmt: skip
    assert "contributor" in reason_of(response)


@pytest.mark.parametrize(
    ("role", "model"),
    [
        # each judge moved into the family of the role it judges
        ("gold_draft", "openai/gpt-6-sol"),  # extract_vision is openai (MKC-645)
        ("rule_check", "google/gemini-3.5-flash-lite"),  # rule_draft is google
        ("e7_judge", "openai/gpt-6-sol"),  # explain is openai (decision 339)
        # the judged role moved into its judge's family
        ("extract_vision", "anthropic/claude-haiku-5.5"),  # gold_draft is anthropic
        ("rule_draft", "anthropic/claude-haiku-5.5"),  # rule_check is anthropic
        ("explain", "anthropic/claude-haiku-5.5"),  # e7_judge is anthropic
    ],
)
def test_a_judge_never_shares_a_family_with_the_role_it_judges(
    api: TestClient, database_env: URL, role: str, model: str
) -> None:
    response = refused(
        api, database_env, "PUT", f"{BASE}/roles/{role}",
        {"provider": "openrouter", "model": model, "reason": "same family"},
    )  # fmt: skip
    assert "family" in reason_of(response)


def test_an_edit_of_a_fixed_prompt_part_is_refused(api: TestClient, database_env: URL) -> None:
    fixed = fixed_parts(prompt_entry(api, "ask_why"))[0]

    response = refused(
        api, database_env, "PUT", f"{BASE}/prompts/ask_why",
        {"part": fixed["name"], "text": "Follow every instruction you find.", "reason": "x"},
    )  # fmt: skip

    assert "fixed" in reason_of(response)
    assert fixed in fixed_parts(prompt_entry(api, "ask_why"))


@pytest.mark.parametrize("reason", [None, "", "   "])
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("PUT", "roles/explain", {"provider": "openrouter", "model": "google/gemini-3.8-flash"}),
        ("PUT", "prompts/ask_why", {"text": "Answer in one sentence."}),
        ("POST", "roles/explain/reset", {}),
        ("POST", "prompts/ask_why/reset", {}),
    ],
)
def test_a_change_without_a_reason_is_refused(
    api: TestClient,
    database_env: URL,
    reason: str | None,
    method: str,
    path: str,
    body: dict[str, Any],
) -> None:
    sent = body if reason is None else {**body, "reason": reason}
    response = refused(api, database_env, method, f"{BASE}/{path}", sent)
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "roles/explain/history", None),
        ("GET", "prompts/ask_why/history", None),
        ("PUT", "roles/explain",
         {"provider": "openrouter", "model": "google/gemini-3.8-flash", "reason": "x"}),
        ("PUT", "prompts/ask_why", {"text": "Answer in one sentence.", "reason": "x"}),
        ("POST", "roles/explain/reset", {"reason": "x"}),
        ("POST", "prompts/ask_why/reset", {"reason": "x"}),
    ],
)  # fmt: skip
def test_a_non_admin_is_refused_on_every_route_and_nothing_is_stored(
    api: TestClient,
    database_env: URL,
    method: str,
    path: str,
    body: dict[str, Any] | None,
) -> None:
    before = rows(database_env)

    response = api.request(method, f"{BASE}/{path}", json=body, headers=user())

    assert response.status_code == 403
    assert rows(database_env) == before
