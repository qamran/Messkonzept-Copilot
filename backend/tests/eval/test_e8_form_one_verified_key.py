"""MKC-440 red tests (test agent): one `verified` key per answered item.

An open item may already carry an explicit `verified: null` (or `verified: ~`) line. The
form (MKC-355, `mkc.api.eval_sets`) appended a second `verified:` line; PyYAML and
`load_set` take the last one, but a strict YAML reader refuses the file. The answer must
replace that line instead (coordinator ruling 3, handoff/lane-c.md).

Pinned: after an answer the item's mapping has exactly one `verified` key, the file loads
with a duplicate-key-refusing loader, `load_set` reads the answer, the item leaves the list,
and every other line of the file is kept, in order. Where `answered_at` and `opened_at` land
is left to the development agent.

Coordinator answer 7 (development agent): the other null spellings, a bare `verified:` line
and `answered_at` or `opened_at` set to `null` or `~`, also end with exactly one key each.

Guards (green before the change): an item with no `verified` line; the strict loader itself;
the repo's four set files load strictly, and an answer leaves them byte-for-byte as they were
before the test (coordinator answer 8: a before/after hash, not a pinned digest, so MKC-365's
verification pass can change them).
"""

import hashlib
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from cryptography.hazmat.primitives.asymmetric import rsa

from mkc.eval.e8_sets import SET_NAMES, SETS_DIR, check_set, load_set
from tests.eval.e8_form_fixtures import FILES, TRIAGE, write_sets
from tests.eval.test_e8_form_api import _answer, _client, _file, _find, _item, _items

OPENED = "2026-12-03T09:12:00+00:00"
ITEM = "tr-dev-05"
CHECK = "  check: false\n- id: tr-dev-06"
"""The end of `tr-dev-05`'s block in the triage fixture (its last key, then the next item)."""
TEXT = "  text: 'Allgemeine Hinweise zu Messkonzepten mit einer Skizze der Zählerplätze.'\n"


class StrictLoader(yaml.SafeLoader):
    """A safe loader that refuses a mapping with a repeated key."""


def _construct_mapping(loader: StrictLoader, node: yaml.MappingNode, deep: bool = False) -> Any:
    seen: set[Any] = set()
    for key_node, _value in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        seen.add(key)
    return loader.construct_mapping(node, deep=deep)


StrictLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_mapping,  # type: ignore[arg-type]
)


def strict_load(text: str) -> Any:
    return yaml.load(text, Loader=StrictLoader)  # a SafeLoader subclass


def _verified_keys(text: str, item_id: str, name: str = "verified") -> int:
    """How many `name` keys the item's own mapping holds (`compose` keeps repeats)."""
    root = yaml.compose(text)
    assert isinstance(root, yaml.MappingNode)
    items = next(v for k, v in root.value if k.value == "items")
    node = next(
        n for n in items.value if [v.value for k, v in n.value if k.value == "id"] == [item_id]
    )
    return sum(1 for k, _v in node.value if k.value == name)


_ANSWER_LINE = re.compile(r"^\s*(verified|answered_at|opened_at):")


def _kept(text: str, item_id: str) -> list[str]:
    """The file's lines without the answer's keys of `item_id`'s block."""
    kept: list[str] = []
    inside = False
    for line in text.splitlines():
        if line.startswith("- id: "):
            inside = line == f"- id: {item_id}"
        if inside and _ANSWER_LINE.match(line):
            continue
        kept.append(line)
    return kept


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


SHAPES = {
    "null-last": TRIAGE.replace(CHECK, "  check: false\n  verified: null\n- id: tr-dev-06"),
    "tilde-last": TRIAGE.replace(CHECK, "  check: false\n  verified: ~\n- id: tr-dev-06"),
    "null-mid": TRIAGE.replace(TEXT, TEXT + "  verified: null\n"),
    "tilde-mid": TRIAGE.replace(TEXT, TEXT + "  verified: ~\n"),
}

OTHER_NULLS = {
    "bare-verified-last": TRIAGE.replace(CHECK, "  check: false\n  verified:\n- id: tr-dev-06"),
    "bare-verified-mid": TRIAGE.replace(TEXT, TEXT + "  verified:\n"),
    "answered-null": TRIAGE.replace(CHECK, "  check: false\n  answered_at: null\n- id: tr-dev-06"),
    "answered-tilde": TRIAGE.replace(TEXT, TEXT + "  answered_at: ~\n"),
    "opened-null": TRIAGE.replace(TEXT, TEXT + "  opened_at: null\n"),
    "opened-tilde": TRIAGE.replace(CHECK, "  check: false\n  opened_at: ~\n- id: tr-dev-06"),
    "all-three": TRIAGE.replace(
        CHECK,
        "  check: false\n  verified:\n  answered_at: ~\n  opened_at: null\n- id: tr-dev-06",
    ),
}
"""Coordinator answer 7: the other null spellings (development agent's tests)."""


def _answer_triage(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    root: Path,
    raw: bytes,
    verified: bool = False,
) -> str:
    write_sets(root)
    _file(root, "triage").write_bytes(raw)
    client = _client(key, monkeypatch, root)
    items = _items(client, key)
    version = _find(items, "triage", ITEM)["version"]
    response = _answer(client, key, "triage", ITEM, verified, version, opened_at=OPENED)
    assert response.status_code == 200, response.text
    assert all(i["id"] != ITEM for i in _items(client, key))
    return _file(root, "triage").read_bytes().decode("utf-8")


def test_the_shapes_are_open_items_with_an_explicit_null() -> None:
    """Fixture guard: each shape holds one `verified` key, null, and is still open."""
    for name, text in SHAPES.items():
        assert text != TRIAGE, name
        assert _verified_keys(text, ITEM) == 1, name
        assert strict_load(text)["items"][4]["verified"] is None, name


@pytest.mark.parametrize("shape", sorted(SHAPES))
@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_answering_an_explicit_null_leaves_one_verified_key(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    shape: str,
    newline: str,
) -> None:
    before = SHAPES[shape].replace("\n", newline)
    after = _answer_triage(key, monkeypatch, tmp_path, before.encode("utf-8"))

    assert _verified_keys(after, ITEM) == 1
    data = strict_load(after)  # raises on a repeated key
    assert data["items"][4]["verified"] is False
    item = _item(tmp_path, "triage", ITEM)
    assert item.verified is False
    assert item.answered_at is not None
    assert item.opened_at is not None
    assert check_set(load_set(_file(tmp_path, "triage"))) == []
    assert _kept(after, ITEM) == _kept(before, ITEM)
    assert ("\r\n" in after) == (newline == "\r\n")
    if newline == "\r\n":
        assert "\n" not in after.replace("\r\n", "")


@pytest.mark.parametrize("verified", [True, False])
def test_the_answer_replaces_the_null_whatever_the_label(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, verified: bool
) -> None:
    after = _answer_triage(
        key, monkeypatch, tmp_path, SHAPES["null-last"].encode("utf-8"), verified
    )
    assert strict_load(after)["items"][4]["verified"] is verified
    assert "verified: null" not in after


def test_an_item_without_a_verified_line_gets_one(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Guard (green before the change): the MKC-355 shape still works."""
    after = _answer_triage(key, monkeypatch, tmp_path, TRIAGE.encode("utf-8"))
    assert _verified_keys(after, ITEM) == 1
    assert strict_load(after)["items"][4]["verified"] is False
    assert _kept(after, ITEM) == _kept(TRIAGE, ITEM)


def test_the_strict_loader_refuses_a_repeated_key() -> None:
    """Guard: the loader the tests above lean on does refuse a duplicate."""
    with pytest.raises(yaml.constructor.ConstructorError, match="duplicate key"):
        strict_load("items:\n- id: a\n  verified: null\n  verified: false\n")
    assert strict_load("items:\n- id: a\n  verified: null\n") == {
        "items": [{"id": "a", "verified": None}]
    }


def test_the_fixture_sets_and_the_repo_sets_load_strictly() -> None:
    """Guard: no set file today has a repeated key."""
    for name, text in FILES.items():
        assert strict_load(text)["set"] == name
    for name in SET_NAMES:
        assert strict_load((SETS_DIR / f"{name}.yaml").read_text(encoding="utf-8"))["set"] == name


def test_the_other_null_shapes_are_open_items() -> None:
    """Fixture guard: each shape changed the fixture, loads strictly and is still open."""
    for name, text in OTHER_NULLS.items():
        assert text != TRIAGE, name
        item = strict_load(text)["items"][4]
        assert item["id"] == ITEM, name
        assert item.get("verified") is None, name


@pytest.mark.parametrize("shape", sorted(OTHER_NULLS))
@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_every_null_spelling_ends_with_one_key_each(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    shape: str,
    newline: str,
) -> None:
    """Coordinator answer 7: a bare `verified:` and null `answered_at` / `opened_at` lines."""
    before = OTHER_NULLS[shape].replace("\n", newline)
    after = _answer_triage(key, monkeypatch, tmp_path, before.encode("utf-8"), True)

    for name in ("verified", "answered_at", "opened_at"):
        assert _verified_keys(after, ITEM, name) == 1, name
    data = strict_load(after)["items"][4]
    assert data["verified"] is True
    assert data["answered_at"] is not None
    assert data["opened_at"] is not None
    assert check_set(load_set(_file(tmp_path, "triage"))) == []
    assert _kept(after, ITEM) == _kept(before, ITEM)
    if newline == "\r\n":
        assert "\n" not in after.replace("\r\n", "")


def _digests() -> dict[str, str]:
    return {
        name: hashlib.sha256((SETS_DIR / f"{name}.yaml").read_bytes()).hexdigest()
        for name in SET_NAMES
    }


def test_an_answer_leaves_the_repo_set_files_as_they_were(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Guard (coordinator answer 8, replacing the test agent's pinned digests): the answer
    works on temp copies, and the four repo set files hash the same after it as before."""
    before = _digests()
    _answer_triage(key, monkeypatch, tmp_path, SHAPES["null-last"].encode("utf-8"))
    assert _digests() == before


REFUSED = {
    "answered-set": TRIAGE.replace(
        CHECK, "  check: false\n  answered_at: '2026-12-01T08:00:00+00:00'\n- id: tr-dev-06"
    ),
    "null-not-alone": TRIAGE.replace(
        "- id: tr-dev-05\n  split: dev\n", "- verified: null\n  id: tr-dev-05\n  split: dev\n"
    ),
    "null-with-comment": TRIAGE.replace(
        CHECK, "  check: false\n  verified: null  # ask the user\n- id: tr-dev-06"
    ),
}
"""Open items the form cannot answer without a repeated key or a lost comment (development
agent's tests)."""


@pytest.mark.parametrize("shape", sorted(REFUSED))
def test_an_answer_that_would_repeat_a_key_is_refused(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shape: str
) -> None:
    """Decision 169: a non-null `answered_at` already set, a null key that shares its line
    with the item's dash, or a null line with a comment (cutting it would lose the comment) is
    refused with 422 by the layout check; the file is unchanged."""
    raw = REFUSED[shape].encode("utf-8")
    assert REFUSED[shape] != TRIAGE
    write_sets(tmp_path)
    _file(tmp_path, "triage").write_bytes(raw)
    client = _client(key, monkeypatch, tmp_path)
    version = _find(_items(client, key), "triage", ITEM)["version"]
    response = _answer(client, key, "triage", ITEM, False, version, opened_at=OPENED)
    assert response.status_code == 422, response.text
    assert "layout check" in response.json()["detail"]
    assert _file(tmp_path, "triage").read_bytes() == raw


def test_a_null_opened_at_stays_when_the_answer_sends_none(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Only the keys the answer writes are cut: without `opened_at` in the answer, the item's
    `opened_at: null` line stays, once, and the null `verified` is still replaced."""
    before = TRIAGE.replace(
        CHECK, "  check: false\n  verified: ~\n  opened_at: null\n- id: tr-dev-06"
    )
    write_sets(tmp_path)
    _file(tmp_path, "triage").write_bytes(before.encode("utf-8"))
    client = _client(key, monkeypatch, tmp_path)
    version = _find(_items(client, key), "triage", ITEM)["version"]
    response = _answer(client, key, "triage", ITEM, False, version)
    assert response.status_code == 200, response.text
    after = _file(tmp_path, "triage").read_bytes().decode("utf-8")
    for name in ("verified", "answered_at", "opened_at"):
        assert _verified_keys(after, ITEM, name) == 1, name
    assert "  opened_at: null\n" in after
    assert strict_load(after)["items"][4]["verified"] is False
