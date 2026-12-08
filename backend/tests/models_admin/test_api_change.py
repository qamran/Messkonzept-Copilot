"""MKC-595.14 (issue #609), success criterion 2 (the store side): an admin changes a role's
model or a prompt's editable part with a reason; each change is a new, append-only version
with who, when and why; reset returns to the file default.

Pinned interface (test agent):

- `PUT /api/admin/models/roles/{role}` body `{provider, model, reason, price?}` (`price`
  {`input`, `output`, `source`} for a model `models.yaml` has no price for; any other field
  is a 422). 200 returns the role's entry as in `GET /api/admin/models`; its `version` is
  `<role>.db<id>` (`<id>` the stored row's id) and `last_change` is {`by` (the token's `sub`),
  `at` (ISO 8601), `reason`}. 404 for an unknown role.
- `PUT /api/admin/models/prompts/{prompt_id}` body `{text, reason, part?}`: `text` replaces
  the prompt's editable part (`part` names it; omitted = the prompt's first editable part).
  200 returns the prompt's entry; its `version` is `<prompt_id>.db<id>`. The fixed parts
  stay byte for byte. 404 for an unknown prompt.
- `POST /api/admin/models/roles/{role}/reset` and `POST /api/admin/models/prompts/{id}/reset`
  body `{reason}`: adds a version that points back to the file; the entry's `version` is the
  default again (`<role>.default`, the file version such as `ask_why.v1`). 200 returns the
  entry.
- `GET /api/admin/models/roles/{role}/history` and `.../prompts/{id}/history`: every stored
  version, newest first: {`version`, `by`, `at`, `reason`, `reset` (bool)} plus the value
  (`provider` and `model` for a role, `text` for a prompt; null on a reset).
- The store is append-only: no row of table `model_setting` is ever updated or deleted.
"""

import re
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.engine import URL

from tests.models_admin.helpers import (
    ADMIN_ID,
    BASE,
    admin,
    api,
    editable_part,
    fixed_parts,
    prompt_entry,
    role_entry,
    rows,
)

__all__ = ["api"]

ROLE = f"{BASE}/roles/explain"
PROMPT = f"{BASE}/prompts/ask_why"
# Priced in models.yaml and of explain's own family (google), so no judge shares it: legal.
NEW = {"provider": "openrouter", "model": "google/gemini-3.8-flash"}
OTHER = "google/gemini-3.5-flash-lite"


def put_role(api: TestClient, reason: str = "try the stronger model", **body: Any) -> Any:
    return api.put(ROLE, json={**NEW, "reason": reason, **body}, headers=admin())


def put_prompt(api: TestClient, text: str, reason: str = "shorter answers") -> Any:
    return api.put(PROMPT, json={"text": text, "reason": reason}, headers=admin())


# --- a role's model -------------------------------------------------------------------------


def test_a_role_change_is_a_new_version_with_who_when_and_why(api: TestClient) -> None:
    before = datetime.now(UTC)

    response = put_role(api)

    assert response.status_code == 200, response.text
    entry = response.json()
    assert (entry["provider"], entry["model"]) == (NEW["provider"], NEW["model"])
    assert re.fullmatch(r"explain\.db\d+", entry["version"])
    change = entry["last_change"]
    assert change["by"] == ADMIN_ID
    assert change["reason"] == "try the stronger model"
    at = datetime.fromisoformat(change["at"])
    assert before - timedelta(seconds=5) <= at <= datetime.now(UTC) + timedelta(seconds=5)
    assert role_entry(api, "explain")["version"] == entry["version"]


def test_the_role_history_lists_every_version_newest_first(api: TestClient) -> None:
    first = put_role(api, reason="first").json()["version"]
    second = put_role(api, reason="second", model=OTHER).json()["version"]

    history = api.get(f"{ROLE}/history", headers=admin())

    assert history.status_code == 200
    versions = history.json()
    assert [v["version"] for v in versions] == [second, first]
    assert [v["reason"] for v in versions] == ["second", "first"]
    assert versions[0]["model"] == OTHER
    assert versions[1]["model"] == NEW["model"]
    assert all(v["by"] == ADMIN_ID and v["reset"] is False for v in versions)


def test_reset_returns_the_role_to_its_file_default(api: TestClient) -> None:
    default = role_entry(api, "explain")
    put_role(api)

    response = api.post(f"{ROLE}/reset", json={"reason": "back to the file"}, headers=admin())

    assert response.status_code == 200, response.text
    entry = role_entry(api, "explain")
    assert (entry["provider"], entry["model"]) == (default["provider"], default["model"])
    assert entry["version"] == "explain.default"
    assert entry["last_change"]["reason"] == "back to the file"
    newest = api.get(f"{ROLE}/history", headers=admin()).json()[0]
    assert newest["reset"] is True
    assert newest["reason"] == "back to the file"


def test_an_unknown_role_is_404(api: TestClient) -> None:
    response = api.put(f"{BASE}/roles/no_such_role", json={**NEW, "reason": "x"}, headers=admin())
    assert response.status_code == 404


def test_a_model_without_a_file_price_is_accepted_with_an_entered_price(
    api: TestClient,
) -> None:
    price = {"input": 0.2, "output": 0.8, "source": "OpenRouter ZDR list 08.12.2026"}

    response = put_role(api, model="mistralai/mistral-small-9", price=price)

    assert response.status_code == 200, response.text
    entry = role_entry(api, "explain")
    assert entry["model"] == "mistralai/mistral-small-9"
    assert float(entry["price"]["input"]) == 0.2
    assert float(entry["price"]["output"]) == 0.8


# --- a prompt's editable part ---------------------------------------------------------------


def test_a_prompt_edit_replaces_only_the_editable_part(api: TestClient) -> None:
    before = prompt_entry(api, "ask_why")
    fixed = fixed_parts(before)
    assert fixed, "ask_why has fixed parts"

    response = put_prompt(api, "Answer in one sentence.")

    assert response.status_code == 200, response.text
    after = prompt_entry(api, "ask_why")
    assert re.fullmatch(r"ask_why\.db\d+", after["version"])
    assert after["version"] == response.json()["version"]
    assert editable_part(after)["text"] == "Answer in one sentence."
    assert fixed_parts(after) == fixed
    assert "Answer in one sentence." in after["full_text"]
    assert after["last_change"]["by"] == ADMIN_ID
    assert after["last_change"]["reason"] == "shorter answers"


def test_the_prompt_history_and_reset_to_the_file(api: TestClient) -> None:
    default = prompt_entry(api, "ask_why")
    edited = put_prompt(api, "Answer in one sentence.").json()["version"]

    reset = api.post(f"{PROMPT}/reset", json={"reason": "undo"}, headers=admin())

    assert reset.status_code == 200, reset.text
    after = prompt_entry(api, "ask_why")
    assert after["version"] == "ask_why.v1"
    assert after["parts"] == default["parts"]
    history = api.get(f"{PROMPT}/history", headers=admin()).json()
    assert [h["reset"] for h in history] == [True, False]
    assert history[1]["version"] == edited
    assert history[1]["text"] == "Answer in one sentence."
    assert history[0]["reason"] == "undo"


def test_an_unknown_prompt_is_404(api: TestClient) -> None:
    response = api.put(
        f"{BASE}/prompts/no_such_prompt", json={"text": "x", "reason": "y"}, headers=admin()
    )
    assert response.status_code == 404


# --- append-only ----------------------------------------------------------------------------


def test_the_store_only_ever_appends(api: TestClient, database_env: URL) -> None:
    put_role(api)
    put_prompt(api, "Answer in one sentence.")
    first = rows(database_env)
    assert len(first) == 2

    put_role(api, reason="again")
    api.post(f"{ROLE}/reset", json={"reason": "back"}, headers=admin())
    api.post(f"{PROMPT}/reset", json={"reason": "back"}, headers=admin())

    after = rows(database_env)
    assert len(after) == 5
    assert after[:2] == first
