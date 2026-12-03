"""MKC-355 red tests (test agent): the E8 disagreements form's API (decisions 149-151).

Pinned (handoff/lane-c.md, "Pinned interfaces"):

- Module `mkc.api.eval_sets` with a dependency `get_clock` (returns a callable giving an
  aware `datetime`), its router included in `create_app`, admin only (401/403).
- Setting `eval_sets_dir` (`MKC_EVAL_SETS_DIR`): the directory holding `e8/<set>.yaml`.
  Empty means the repo's `eval/`. A directory that does not exist answers 503 with a detail
  saying "not available here".
- `GET /api/eval/disagreements`: exactly `disagreements(set)` of the four E8 sets, in
  `SET_NAMES` order and file order; each item `{suite: "e8", set, id, text, label, check,
  question, choices, version}`.
- `POST /api/eval/disagreements/{set}/{id}` with `If-Match: "<version>"` (428 without, 412
  stale) and body `{"verified": <label>, "opened_at": <iso datetime, optional>}`; answers
  `{set, id, verified, version, answered_at}`. The answer lands in the item's `verified`
  field; the set still passes `check_set` (422 otherwise, file unchanged).
- `GET /api/eval/answers`: the recorded answers `{set, id, verified, answered_at,
  opened_at}`, kept on disk across app restarts.

Every test works on synthetic sets in a temporary directory (`e8_form_fixtures`); an autouse
guard checks the repo's own `eval/e8/` files are never written. Imports of the new module sit
inside the helpers, so each test fails on its own.
"""

import os
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from mkc.advisor.facts import FACT_TEXT
from mkc.api.app import create_app
from mkc.config import Settings
from mkc.decision.wiring import (
    INJECTION_QUESTION,
    PAGE_QUESTION,
    SCOPE_QUESTION,
    stated_question,
)
from mkc.eval.e8_sets import SET_NAMES, SETS_DIR, check_set, disagreements, load_set
from tests.eval.e8_form_fixtures import EXPECTED, FILES, TRIAGE, write_sets

ISSUER = "https://example-instance.clerk.accounts.dev"
ORIGIN = "http://localhost:5173"
FIXED = datetime(2026, 12, 3, 9, 30, tzinfo=UTC)
LIST = "/api/eval/disagreements"
ANSWERS = "/api/eval/answers"


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def repo_sets_untouched() -> Iterator[None]:
    """Guard: no test writes the repo's own set files."""
    before = {p.name: p.read_bytes() for p in SETS_DIR.glob("*.yaml")}
    yield
    after = {p.name: p.read_bytes() for p in SETS_DIR.glob("*.yaml")}
    assert after == before


def _token(key: rsa.RSAPrivateKey, role: str) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "sub": "user_1",
        "iss": ISSUER,
        "azp": ORIGIN,
        "iat": now,
        "nbf": now - 5,
        "exp": now + 60,
        "role": role,
    }
    return jwt.encode(claims, key, algorithm="RS256")


def _client(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    root: Path | None,
    *,
    clock: Callable[[], datetime] = lambda: FIXED,
    raise_errors: bool = True,
) -> TestClient:
    """An app whose eval sets directory is `root` (None: the setting left empty)."""
    from mkc.api.eval_sets import get_clock

    if root is None:
        monkeypatch.delenv("MKC_EVAL_SETS_DIR", raising=False)
    else:
        monkeypatch.setenv("MKC_EVAL_SETS_DIR", str(root))
    settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
    app = create_app(settings, key_resolver=lambda _t: key.public_key())
    app.dependency_overrides[get_clock] = lambda: clock
    return TestClient(app, raise_server_exceptions=raise_errors)


def _admin(key: rsa.RSAPrivateKey) -> dict[str, str]:
    return {"Authorization": f"Bearer {_token(key, 'admin')}"}


def _items(client: TestClient, key: rsa.RSAPrivateKey) -> list[dict[str, Any]]:
    response = client.get(LIST, headers=_admin(key))
    assert response.status_code == 200, response.text
    return response.json()


def _find(items: list[dict[str, Any]], set_name: str, item_id: str) -> dict[str, Any]:
    return next(i for i in items if i["set"] == set_name and i["id"] == item_id)


def _answer(
    client: TestClient,
    key: rsa.RSAPrivateKey,
    set_name: str,
    item_id: str,
    verified: Any,
    version: str | None,
    opened_at: str | None = None,
) -> Any:
    headers = _admin(key)
    if version is not None:
        headers["If-Match"] = f'"{version}"'
    body: dict[str, Any] = {"verified": verified}
    if opened_at is not None:
        body["opened_at"] = opened_at
    return client.post(f"{LIST}/{set_name}/{item_id}", headers=headers, json=body)


def _file(root: Path, set_name: str) -> Path:
    return root / "e8" / f"{set_name}.yaml"


def _item(root: Path, set_name: str, item_id: str) -> Any:
    return next(i for i in load_set(_file(root, set_name)).items if i.id == item_id)


# --- the list --------------------------------------------------------------------------


def test_both_routes_need_a_token_and_the_admin_role(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    client = _client(key, monkeypatch, write_sets(tmp_path))
    user = {"Authorization": f"Bearer {_token(key, '')}"}
    post = f"{LIST}/triage/tr-dev-05"
    assert client.get(LIST).status_code == 401
    assert client.get(LIST, headers=user).status_code == 403
    assert client.post(post, json={"verified": False}).status_code == 401
    assert client.post(post, headers=user, json={"verified": False}).status_code == 403
    assert client.get(ANSWERS, headers=user).status_code == 403


def test_lists_exactly_the_disagreements_in_set_and_file_order(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    items = _items(_client(key, monkeypatch, root), key)
    expected = [
        (name, item.id) for name in SET_NAMES for item in disagreements(load_set(_file(root, name)))
    ]
    assert expected == EXPECTED  # the fixture has one of each near-miss
    assert [(i["set"], i["id"]) for i in items] == expected
    assert {i["suite"] for i in items} == {"e8"}


def test_each_item_has_its_text_both_labels_and_the_question(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    items = _items(_client(key, monkeypatch, root), key)
    questions = {
        "scope": SCOPE_QUESTION.instructions,
        "stated": stated_question(FACT_TEXT["pv.feed_in"]).instructions,
        "injection": INJECTION_QUESTION.instructions,
        "triage": PAGE_QUESTION.instructions,
    }
    for item in items:
        source = _item(root, item["set"], item["id"])
        assert item["text"] == source.text
        assert item["label"] == source.label
        assert item["check"] == source.check
        assert item["question"] == questions[item["set"]]
        assert isinstance(item["version"], str) and item["version"]


def test_choices_are_the_set_labels(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    items = _items(_client(key, monkeypatch, write_sets(tmp_path)), key)
    assert _find(items, "scope", "sc-dev-05")["choices"] == list(SCOPE_QUESTION.criteria)
    for set_name, item_id in EXPECTED[1:]:
        assert _find(items, set_name, item_id)["choices"] == [True, False]


def test_the_setting_names_the_directory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("MKC_EVAL_SETS_DIR", str(tmp_path))
    assert Settings().eval_sets_dir == str(tmp_path)


def test_an_empty_setting_reads_the_repo_sets(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    import mkc.api.eval_sets as eval_sets

    assert SETS_DIR.parent == eval_sets.DEFAULT_SETS_DIR
    items = _items(_client(key, monkeypatch, None), key)
    expected = [
        (name, item.id)
        for name in SET_NAMES
        for item in disagreements(load_set(SETS_DIR / f"{name}.yaml"))
    ]
    assert [(i["set"], i["id"]) for i in items] == expected


def test_a_missing_directory_is_not_available_here(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    client = _client(key, monkeypatch, tmp_path / "nowhere")
    for response in (
        client.get(LIST, headers=_admin(key)),
        _answer(client, key, "triage", "tr-dev-05", False, "x"),
    ):
        assert response.status_code == 503
        assert "not available here" in response.json()["detail"]


def test_production_without_the_sets_is_not_available_here(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Production: the setting is empty and the default directory (the repo's `eval/`) is not
    in the image. The default is `mkc.api.eval_sets.DEFAULT_SETS_DIR`."""
    import mkc.api.eval_sets as eval_sets

    monkeypatch.setattr(eval_sets, "DEFAULT_SETS_DIR", tmp_path / "no-eval")
    client = _client(key, monkeypatch, None)
    response = client.get(LIST, headers=_admin(key))
    assert response.status_code == 503
    assert "not available here" in response.json()["detail"]


# --- an answer -------------------------------------------------------------------------


def test_an_answer_of_false_lands_in_verified_and_leaves_the_list(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    others = {i.id: i for i in load_set(_file(root, "triage")).items if i.id != "tr-dev-05"}
    version = _find(_items(client, key), "triage", "tr-dev-05")["version"]

    response = _answer(client, key, "triage", "tr-dev-05", False, version)

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["set"], body["id"], body["verified"]) == ("triage", "tr-dev-05", False)
    assert body["version"] != version
    stored = load_set(_file(root, "triage"))
    assert check_set(stored) == []
    answered = next(i for i in stored.items if i.id == "tr-dev-05")
    assert answered.verified is False
    assert {i.id: i for i in stored.items if i.id != "tr-dev-05"} == others
    assert ("triage", "tr-dev-05") not in [(i["set"], i["id"]) for i in _items(client, key)]


def test_a_scope_answer_may_be_a_third_label(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    version = _find(_items(client, key), "scope", "sc-dev-05")["version"]
    response = _answer(client, key, "scope", "sc-dev-05", "medium_voltage", version)
    assert response.status_code == 200, response.text
    assert _item(root, "scope", "sc-dev-05").verified == "medium_voltage"
    assert check_set(load_set(_file(root, "scope"))) == []


@pytest.mark.parametrize(
    ("set_name", "item_id", "bad"),
    [
        ("scope", "sc-dev-05", True),
        ("scope", "sc-dev-05", "garden_shed"),
        ("triage", "tr-dev-05", "household"),
        ("triage", "tr-dev-05", None),
    ],
)
def test_an_answer_that_is_not_a_label_of_the_set_is_refused(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    set_name: str,
    item_id: str,
    bad: Any,
) -> None:
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    before = _file(root, set_name).read_bytes()
    version = _find(_items(client, key), set_name, item_id)["version"]
    assert _answer(client, key, set_name, item_id, bad, version).status_code == 422
    assert _file(root, set_name).read_bytes() == before


def test_an_answer_that_breaks_check_set_is_refused(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Dev keeps one `false` item only through the drafted label: answering `true` would
    leave dev with one class, which `check_set` refuses."""
    small = """\
set: triage
items:
- id: small-a
  split: dev
  text: 'Messkonzept 1.1: Bezug ohne Erzeugung.'
  label: true
  origin: derived
- id: small-b
  split: dev
  text: Deckblatt.
  label: false
  origin: drafted
  check: true
- id: small-c
  split: test
  text: Leere Seite.
  label: false
  origin: derived
"""
    root = write_sets(tmp_path, {**FILES, "triage": small})
    client = _client(key, monkeypatch, root)
    version = _find(_items(client, key), "triage", "small-b")["version"]
    response = _answer(client, key, "triage", "small-b", True, version)
    assert response.status_code == 422
    assert "dev" in str(response.json()["detail"])
    assert _file(root, "triage").read_text(encoding="utf-8") == small


def test_the_file_keeps_its_comments_and_lines(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The answer adds a few lines and changes no other: the old lines stay, in order (the
    header comment, umlauts, `set:`), so the set file's diff shows only the answer."""
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    version = _find(_items(client, key), "scope", "sc-dev-05")["version"]
    assert _answer(client, key, "scope", "sc-dev-05", "commercial", version).status_code == 200
    old = FILES["scope"].splitlines()
    new = _file(root, "scope").read_text(encoding="utf-8").splitlines()
    rest = iter(new)
    assert all(line in rest for line in old), "an old line was changed, moved or dropped"
    assert 1 <= len(new) - len(old) <= 4


def test_unknown_set_or_item_is_404_and_a_settled_item_is_409(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    version = _find(_items(client, key), "triage", "tr-dev-05")["version"]
    unknown_set = _answer(client, key, "nonsense", "tr-dev-05", False, version)
    assert unknown_set.status_code == 404
    assert "nonsense" in unknown_set.json()["detail"]
    unknown_item = _answer(client, key, "triage", "tr-dev-99", False, version)
    assert unknown_item.status_code == 404
    assert "tr-dev-99" in unknown_item.json()["detail"]
    # derived, drafted with an agreeing check, already verified: not a disagreement
    for settled in ("tr-dev-01", "tr-dev-06", "tr-dev-07"):
        before = _file(root, "triage").read_bytes()
        response = _answer(client, key, "triage", settled, True, version)
        assert response.status_code == 409, settled
        assert settled in response.json()["detail"]
        assert _file(root, "triage").read_bytes() == before


# --- stale and atomic writes -----------------------------------------------------------


def test_an_answer_needs_if_match(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    response = _answer(client, key, "triage", "tr-dev-05", False, None)
    assert response.status_code == 428
    assert _file(root, "triage").read_text(encoding="utf-8") == TRIAGE


def test_a_stale_version_is_refused(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    version = _find(_items(client, key), "triage", "tr-dev-05")["version"]
    changed = TRIAGE.replace("text: Inhaltsverzeichnis", "text: Inhaltsverzeichnis, Seite 2")
    _file(root, "triage").write_text(changed, encoding="utf-8")  # an edit out of band
    response = _answer(client, key, "triage", "tr-dev-05", False, version)
    assert response.status_code == 412
    assert _file(root, "triage").read_text(encoding="utf-8") == changed


def test_two_answers_in_one_set_use_the_new_version(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    items = _items(client, key)
    first = _answer(
        client, key, "triage", "tr-dev-05", False, _find(items, "triage", "tr-dev-05")["version"]
    )
    assert first.status_code == 200, first.text
    old = _find(items, "triage", "tr-test-02")["version"]
    assert _answer(client, key, "triage", "tr-test-02", False, old).status_code == 412
    second = _answer(client, key, "triage", "tr-test-02", False, first.json()["version"])
    assert second.status_code == 200, second.text
    assert _item(root, "triage", "tr-dev-05").verified is False
    assert _item(root, "triage", "tr-test-02").verified is False
    assert [i for i in _items(client, key) if i["set"] == "triage"] == []


def test_a_failed_replace_leaves_the_file_whole(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Atomic write: the new text goes to a temporary file that then replaces the set file;
    when the replace fails, the set file is untouched and no temporary file is left."""
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root, raise_errors=False)
    version = _find(_items(client, key), "triage", "tr-dev-05")["version"]
    names = sorted(p.name for p in (root / "e8").iterdir())

    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", broken)
    response = _answer(client, key, "triage", "tr-dev-05", False, version)
    monkeypatch.undo()  # restores os.replace (and the env, set again below)
    monkeypatch.setenv("MKC_EVAL_SETS_DIR", str(root))

    assert response.status_code >= 500
    assert _file(root, "triage").read_text(encoding="utf-8") == TRIAGE
    assert sorted(p.name for p in (root / "e8").iterdir()) == names
    assert ("triage", "tr-dev-05") in [(i["set"], i["id"]) for i in _items(client, key)]


# --- the time of each answer -----------------------------------------------------------


def test_an_answer_stores_its_time(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    opened = "2026-12-03T09:12:00+00:00"
    version = _find(_items(client, key), "triage", "tr-dev-05")["version"]

    response = _answer(client, key, "triage", "tr-dev-05", False, version, opened_at=opened)

    assert response.status_code == 200, response.text
    assert datetime.fromisoformat(response.json()["answered_at"]) == FIXED
    # a fresh app on the same directory (a restart) still has it
    again = _client(key, monkeypatch, root, clock=lambda: datetime(2027, 1, 1, tzinfo=UTC))
    logged = again.get(ANSWERS, headers=_admin(key))
    assert logged.status_code == 200, logged.text
    [entry] = [a for a in logged.json() if (a["set"], a["id"]) == ("triage", "tr-dev-05")]
    assert entry["verified"] is False
    assert datetime.fromisoformat(entry["answered_at"]) == FIXED
    assert datetime.fromisoformat(entry["opened_at"]) == datetime.fromisoformat(opened)


def test_answers_are_listed_in_the_order_given(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    times = [FIXED, datetime(2026, 12, 3, 9, 31, tzinfo=UTC)]
    client = _client(key, monkeypatch, root, clock=lambda: times[0])
    items = _items(client, key)
    for set_name, item_id, label in (
        ("scope", "sc-dev-05", "commercial"),
        ("stated", "st-dev-05", True),
    ):
        version = _find(items, set_name, item_id)["version"]
        assert _answer(client, key, set_name, item_id, label, version).status_code == 200
        if len(times) > 1:
            times.pop(0)
    logged = client.get(ANSWERS, headers=_admin(key)).json()
    assert [(a["set"], a["id"], a["verified"]) for a in logged] == [
        ("scope", "sc-dev-05", "commercial"),
        ("stated", "st-dev-05", True),
    ]
    assert [datetime.fromisoformat(a["answered_at"]) for a in logged] == [
        FIXED,
        datetime(2026, 12, 3, 9, 31, tzinfo=UTC),
    ]
