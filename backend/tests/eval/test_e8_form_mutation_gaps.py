"""MKC-355 mutation pass (test agent): tests for the mutants that survived on
`mkc.api.eval_sets` and matter. Each passes on the code as it is and fails with its mutant
(named in the docstring; the list is in handoff/lane-c.md, "Mutation pass (MKC-355)").
"""

import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from mkc.eval.e8_sets import check_set, load_set
from tests.eval.e8_form_fixtures import TRIAGE, write_sets
from tests.eval.test_e8_form_api import (
    ANSWERS,
    FIXED,
    LIST,
    _admin,
    _answer,
    _client,
    _file,
    _find,
    _item,
    _items,
)

LATER = datetime(2026, 12, 3, 9, 31, tzinfo=UTC)


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _version(client: Any, key: rsa.RSAPrivateKey, name: str, item_id: str) -> str:
    return str(_find(_items(client, key), name, item_id)["version"])


def test_an_empty_if_match_is_a_missing_one(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M1: `If-Match: ""` carries no version, so it is 428 (send the header), not 412."""
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)

    response = _answer(client, key, "triage", "tr-dev-05", False, "")

    assert response.status_code == 428, response.text
    assert _file(root, "triage").read_text(encoding="utf-8") == TRIAGE


def test_an_unknown_set_is_404_before_the_header_is_asked_for(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M3: the order of the refusals (lane file): 404 for an unknown set, then 428."""
    client = _client(key, monkeypatch, write_sets(tmp_path))

    response = _answer(client, key, "nosuchset", "tr-dev-05", False, None)

    assert response.status_code == 404, response.text
    assert "nosuchset" in response.json()["detail"]


@pytest.mark.parametrize("edit", [TRIAGE + "\n", "\n" + TRIAGE, TRIAGE + "# a note\n"])
def test_any_change_to_the_bytes_is_a_new_version(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, edit: str
) -> None:
    """M5: the version covers every byte of the file, blank lines at its ends included."""
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    version = _version(client, key, "triage", "tr-dev-05")
    _file(root, "triage").write_text(edit, encoding="utf-8")  # an edit out of band

    response = _answer(client, key, "triage", "tr-dev-05", False, version)

    assert response.status_code == 412, response.text
    assert _file(root, "triage").read_text(encoding="utf-8") == edit
    assert _version(client, key, "triage", "tr-dev-05") != version


def test_an_item_whose_last_key_is_a_block_scalar(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M6: a block scalar (`text: >-`) as the item's last key ends at the start of the next
    line; the answer goes right after it, before the next item."""
    old = (
        "  text: 'Allgemeine Hinweise zu Messkonzepten mit einer Skizze der Zählerplätze.'\n"
        "  label: true\n  origin: drafted\n  check: false\n"
    )
    new = (
        "  label: true\n  origin: drafted\n  check: false\n"
        "  text: >-\n    Allgemeine Hinweise zu Messkonzepten mit einer\n"
        "    Skizze der Zählerplätze.\n"
    )
    before = TRIAGE.replace(old, new)
    assert before != TRIAGE
    write_sets(tmp_path)
    _file(tmp_path, "triage").write_bytes(before.encode("utf-8"))
    client = _client(key, monkeypatch, tmp_path)
    version = _version(client, key, "triage", "tr-dev-05")

    response = _answer(client, key, "triage", "tr-dev-05", False, version)

    assert response.status_code == 200, response.text
    after = _file(tmp_path, "triage").read_text(encoding="utf-8")
    added = f"  verified: false\n  answered_at: '{FIXED.isoformat()}'\n"
    assert after == before.replace(new, new + added)
    item = _item(tmp_path, "triage", "tr-dev-05")
    assert item.text == "Allgemeine Hinweise zu Messkonzepten mit einer Skizze der Zählerplätze."
    assert item.verified is False
    assert check_set(load_set(_file(tmp_path, "triage"))) == []


def test_the_temporary_file_is_written_next_to_the_set_file(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M9: the replace is atomic only inside one folder, so the temporary file is made in
    the set file's own folder (never the system's temporary folder)."""
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    version = _version(client, key, "triage", "tr-dev-05")
    target = _file(root, "triage")
    seen: list[tuple[Path, Path, bytes]] = []
    real = os.replace

    def spy(src: Any, dst: Any, **kwargs: Any) -> None:
        if Path(dst).resolve() == target.resolve():
            seen.append((Path(src).resolve().parent, Path(src), Path(src).read_bytes()))
        real(src, dst, **kwargs)

    monkeypatch.setattr(os, "replace", spy)
    response = _answer(client, key, "triage", "tr-dev-05", False, version)
    monkeypatch.setattr(os, "replace", real)

    assert response.status_code == 200, response.text
    [(folder, source, written)] = seen
    assert folder == target.resolve().parent
    assert source.name != target.name
    assert written == target.read_bytes()  # the whole new text was there before the replace
    assert sorted(p.name for p in (root / "e8").iterdir()) == sorted(
        f"{name}.yaml" for name in ("injection", "scope", "stated", "triage")
    )


def test_answers_are_sorted_by_their_time_not_by_set(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M15: oldest first, also when a later set (triage) was answered before an earlier one
    (scope), and inside one file when the lower item was answered first."""
    root = write_sets(tmp_path)
    times = [FIXED, LATER, datetime(2026, 12, 3, 9, 32, tzinfo=UTC)]
    client = _client(key, monkeypatch, root, clock=lambda: times.pop(0))
    given = [("triage", "tr-test-02", True), ("scope", "sc-dev-05", "commercial")]
    given.append(("triage", "tr-dev-05", False))
    for set_name, item_id, label in given:
        version = _version(client, key, set_name, item_id)
        assert _answer(client, key, set_name, item_id, label, version).status_code == 200

    logged = client.get(ANSWERS, headers=_admin(key)).json()

    assert [(a["set"], a["id"], a["verified"]) for a in logged] == given
    assert [datetime.fromisoformat(a["answered_at"]) for a in logged] == [
        FIXED,
        LATER,
        datetime(2026, 12, 3, 9, 32, tzinfo=UTC),
    ]


def test_the_write_runs_under_the_lock(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M17: read, version check and replace are one step for the API process: the write
    lock is held while they run and free again after."""
    from mkc.api import eval_sets

    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    version = _version(client, key, "triage", "tr-dev-05")
    held: list[bool] = []
    real = eval_sets._write_answer

    def watched(*args: Any, **kwargs: Any) -> Any:
        held.append(eval_sets._write_lock.locked())
        return real(*args, **kwargs)

    monkeypatch.setattr(eval_sets, "_write_answer", watched)
    response = _answer(client, key, "triage", "tr-dev-05", False, version)

    assert response.status_code == 200, response.text
    assert held == [True]
    assert not eval_sets._write_lock.locked()
    # a refusal frees the lock too
    assert _answer(client, key, "triage", "tr-dev-05", False, version).status_code == 412
    assert held == [True, True]
    assert not eval_sets._write_lock.locked()


def test_items_indented_under_the_items_key(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """M20: the added lines take the indent of the item's own keys (here four spaces: the
    list is indented under `items:`), not a fixed two."""
    head, body = TRIAGE.split("items:\n")
    before = head + "items:\n" + "".join(f"  {line}\n" for line in body.splitlines())
    assert "  - id: tr-dev-05\n    split: dev\n" in before
    write_sets(tmp_path)
    _file(tmp_path, "triage").write_bytes(before.encode("utf-8"))
    client = _client(key, monkeypatch, tmp_path)
    version = _version(client, key, "triage", "tr-dev-05")

    response = _answer(client, key, "triage", "tr-dev-05", False, version)

    assert response.status_code == 200, response.text
    after = _file(tmp_path, "triage").read_text(encoding="utf-8")
    marker = "    check: false\n  - id: tr-dev-06\n"
    added = (
        f"    check: false\n    verified: false\n    answered_at: '{FIXED.isoformat()}'\n"
        "  - id: tr-dev-06\n"
    )
    assert before.count(marker) == 1
    assert after == before.replace(marker, added)
    assert _item(tmp_path, "triage", "tr-dev-05").verified is False
    assert client.get(LIST, headers=_admin(key)).status_code == 200
