"""MKC-440 red tests (test agent): one `verified` key per answered item.

An open item may already carry an explicit `verified: null` (or `verified: ~`) line. The
form (MKC-355, `mkc.api.eval_sets`) appended a second `verified:` line; PyYAML and
`load_set` take the last one, but a strict YAML reader refuses the file. The answer must
replace that line instead (coordinator ruling 3, handoff/lane-c.md).

Pinned: after an answer the item's mapping has exactly one `verified` key, the file loads
with a duplicate-key-refusing loader, `load_set` reads the answer, the item leaves the list,
and every other line of the file is kept, in order. Where `answered_at` and `opened_at` land
is left to the development agent.

Guards (green before the change): an item with no `verified` line; the strict loader itself;
the repo's four set files load strictly and stay byte-for-byte as on `main` `94c6898`.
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

REPO_SETS = {
    "injection": "f6bf00ae84c52c6d60b2c9f206e27856f5eeabab8b61c4afbd0a7c9688aa80c7",
    "scope": "0b315adc52bb6d3a5979a0dc755b188872c052f1edacf60566984840e32a4b8a",
    "stated": "b57853f887b850a91c8cd9a8a61309679423eeecff71e45df3b9848a753f44d6",
    "triage": "dce4935aa3083d005628c2c31b2c7098707c5018064411046a7bf364653ae8fb",
}
"""sha256 of each repo set file with CRLF read as LF, as on `main` `94c6898` (MKC-440's
criterion: the four set files are unchanged). MKC-365's pass changes them; it updates these."""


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


def _verified_keys(text: str, item_id: str) -> int:
    """How many `verified` keys the item's own mapping holds (`compose` keeps repeats)."""
    root = yaml.compose(text)
    assert isinstance(root, yaml.MappingNode)
    items = next(v for k, v in root.value if k.value == "items")
    node = next(
        n for n in items.value if [v.value for k, v in n.value if k.value == "id"] == [item_id]
    )
    return sum(1 for k, _v in node.value if k.value == "verified")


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


def test_the_repo_set_files_are_unchanged() -> None:
    """Guard: MKC-440 leaves the four repo set files byte-for-byte as they are."""
    assert sorted(REPO_SETS) == sorted(SET_NAMES)
    for name, digest in REPO_SETS.items():
        raw = (SETS_DIR / f"{name}.yaml").read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(raw).hexdigest() == digest, name
