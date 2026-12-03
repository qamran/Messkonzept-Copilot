"""MKC-355.1 (development agent): what the test agent's form tests leave open.

The file's bytes outside the answer (line ends, a last line without one, wrapped text), the
strict answer body, the plain-words refusals (coordinator ruling 4) and where the times live
(decision 150: in the set file, one write).
"""

from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from mkc.eval.e8_sets import check_set, load_set
from tests.eval.e8_form_fixtures import FILES, TRIAGE, write_sets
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

OPENED = "2026-12-03T09:12:00+00:00"


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _write(root: Path, name: str, raw: bytes) -> None:
    write_sets(root)
    _file(root, name).write_bytes(raw)


def _version(client: Any, key: rsa.RSAPrivateKey, name: str, item_id: str) -> str:
    return str(_find(_items(client, key), name, item_id)["version"])


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_the_file_keeps_its_line_ends(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, newline: str
) -> None:
    before = TRIAGE.replace("\n", newline).encode("utf-8")
    _write(tmp_path, "triage", before)
    client = _client(key, monkeypatch, tmp_path)
    version = _version(client, key, "triage", "tr-dev-05")

    response = _answer(client, key, "triage", "tr-dev-05", False, version, opened_at=OPENED)

    assert response.status_code == 200, response.text
    after = _file(tmp_path, "triage").read_bytes()
    marker = f"  check: false{newline}- id: tr-dev-06".encode()
    head, tail = before.split(marker)
    added = (
        f"  check: false{newline}  verified: false{newline}"
        f"  answered_at: '{FIXED.isoformat()}'{newline}  opened_at: '{OPENED}'{newline}"
        "- id: tr-dev-06"
    ).encode()
    assert after == head + added + tail


def test_the_last_item_of_a_file_without_a_final_line_end(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    before = TRIAGE.rstrip("\n").encode("utf-8")
    _write(tmp_path, "triage", before)
    client = _client(key, monkeypatch, tmp_path)
    version = _version(client, key, "triage", "tr-test-02")

    assert _answer(client, key, "triage", "tr-test-02", True, version).status_code == 200

    after = _file(tmp_path, "triage").read_bytes()
    assert after.startswith(before + b"\n  verified: true\n  answered_at: ")
    assert _item(tmp_path, "triage", "tr-test-02").verified is True


def test_an_item_whose_text_wraps_and_whose_keys_end_in_a_comment(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The repo's set files wrap long texts onto a continuation line."""
    wrapped = TRIAGE.replace(
        "  text: 'Allgemeine Hinweise zu Messkonzepten mit einer Skizze der Zählerplätze.'\n"
        "  label: true\n  origin: drafted\n  check: false\n",
        "  label: true\n  origin: drafted\n  check: false\n"
        "  text: 'Allgemeine Hinweise zu Messkonzepten mit einer\n"
        "    Skizze der Zählerplätze.'  # wrapped\n",
    )
    assert wrapped != TRIAGE
    _write(tmp_path, "triage", wrapped.encode("utf-8"))
    client = _client(key, monkeypatch, tmp_path)
    version = _version(client, key, "triage", "tr-dev-05")

    assert _answer(client, key, "triage", "tr-dev-05", False, version).status_code == 200

    after = _file(tmp_path, "triage").read_text(encoding="utf-8")
    assert "    Skizze der Zählerplätze.'  # wrapped\n  verified: false\n  answered_at:" in after
    item = _item(tmp_path, "triage", "tr-dev-05")
    assert item.text == "Allgemeine Hinweise zu Messkonzepten mit einer Skizze der Zählerplätze."
    assert check_set(load_set(_file(tmp_path, "triage"))) == []


@pytest.mark.parametrize(
    ("set_name", "item_id", "body"),
    [
        ("triage", "tr-dev-05", {"verified": 1}),
        ("triage", "tr-dev-05", {"verified": "true"}),
        ("scope", "sc-dev-05", {"verified": "commercial\n  label: off_topic"}),
        ("scope", "sc-dev-05", {"verified": "commercial", "opened_at": "2026-12-03T09:12:00"}),
        ("scope", "sc-dev-05", {"verified": "commercial", "note": "x"}),
    ],
)
def test_the_answer_body_is_strict(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    set_name: str,
    item_id: str,
    body: dict[str, Any],
) -> None:
    """No number read as yes, no text reaching the file, no time without a zone."""
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    headers = {**_admin(key), "If-Match": f'"{_version(client, key, set_name, item_id)}"'}
    response = client.post(f"{LIST}/{set_name}/{item_id}", headers=headers, json=body)
    assert response.status_code == 422, response.text
    assert _file(root, set_name).read_text(encoding="utf-8") == FILES[set_name]


def test_a_refused_label_names_the_set_and_its_labels(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    version = _version(client, key, "scope", "sc-dev-05")
    detail = _answer(client, key, "scope", "sc-dev-05", "garden_shed", version).json()["detail"]
    assert "not written" in detail
    assert "'garden_shed' is not a label of set 'scope'" in detail
    assert "medium_voltage" in detail


def test_a_check_set_refusal_says_which_check_in_plain_words(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Coordinator ruling 4: the user can tell the coordinator why the answer did not fit."""
    small = "\n".join(
        [
            "set: triage",
            "items:",
            "- {id: a, split: dev, text: Seite eins, label: true, origin: derived}",
            "- id: b",
            "  split: dev",
            "  text: Seite zwei",
            "  label: false",
            "  origin: drafted",
            "  check: true",
            "- {id: c, split: test, text: Seite drei, label: false, origin: derived}",
            "",
        ]
    )
    _write(tmp_path, "triage", small.encode("utf-8"))
    client = _client(key, monkeypatch, tmp_path)
    response = _answer(client, key, "triage", "b", True, _version(client, key, "triage", "b"))
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert "The answer was not written" in detail
    assert "check_set" in detail
    assert "dev: needs at least two classes to tune on" in detail
    assert "coordinator" in detail
    assert _file(tmp_path, "triage").read_text(encoding="utf-8") == small


def test_an_item_written_on_one_line_is_refused_not_rewritten(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A flow-style item has no block to add a line to: 422 (the layout check), file kept."""
    flow = TRIAGE.replace(
        "- id: tr-test-02\n  split: test\n  text: Leere Seite.\n  label: false\n"
        "  origin: drafted\n  check: true\n",
        "- {id: tr-test-02, split: test, text: Leere Seite., label: false, origin: drafted,"
        " check: true}\n",
    )
    assert flow != TRIAGE
    _write(tmp_path, "triage", flow.encode("utf-8"))
    client = _client(key, monkeypatch, tmp_path)
    version = _version(client, key, "triage", "tr-test-02")
    response = _answer(client, key, "triage", "tr-test-02", True, version)
    assert response.status_code == 422
    assert "layout" in response.json()["detail"]
    assert _file(tmp_path, "triage").read_text(encoding="utf-8") == flow


def test_a_set_file_that_cannot_be_read_is_a_503_naming_it(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for broken in (b"set: triage\nitems: [\n", b"set: scope\nitems: []\n", b"- 1\n"):
        _write(tmp_path, "triage", broken)
        client = _client(key, monkeypatch, tmp_path)
        for response in (
            client.get(LIST, headers=_admin(key)),
            client.get(ANSWERS, headers=_admin(key)),
        ):
            assert response.status_code == 503
            assert "e8/triage.yaml" in response.json()["detail"]
    _file(tmp_path, "triage").unlink()
    missing = _client(key, monkeypatch, tmp_path).get(LIST, headers=_admin(key))
    assert missing.status_code == 503
    assert "not available here" in missing.json()["detail"]
    assert "e8/triage.yaml" in missing.json()["detail"]


def test_the_times_live_in_the_set_file_and_nowhere_else(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Decision 150: the answer and its times are one write to the set file."""
    root = write_sets(tmp_path)
    client = _client(key, monkeypatch, root)
    names = sorted(p.name for p in root.rglob("*"))
    version = _version(client, key, "stated", "st-dev-05")
    assert _answer(client, key, "stated", "st-dev-05", True, version).status_code == 200
    assert sorted(p.name for p in root.rglob("*")) == names
    item = _item(root, "stated", "st-dev-05")
    assert (item.verified, item.answered_at, item.opened_at) == (True, FIXED, None)
    [entry] = client.get(ANSWERS, headers=_admin(key)).json()
    assert entry == {
        "set": "stated",
        "id": "st-dev-05",
        "verified": True,
        "answered_at": FIXED.isoformat(),
        "opened_at": None,
    }


def test_an_item_verified_by_hand_is_not_an_answer_of_the_form(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`tr-dev-07` is verified in the fixture without a time: it is no logged answer."""
    client = _client(key, monkeypatch, write_sets(tmp_path))
    assert client.get(ANSWERS, headers=_admin(key)).json() == []
