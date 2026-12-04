"""MKC-452: the E8 form answers 422, never 500, for a set file it can't safely change.

PR #451 review notes 1 and 2:

1. An anchor on the answered null line (`verified: &n null`) that an alias in another item
   uses (`*n`): the cut removes the anchor, the cut text no longer composes, and the error must
   end as the layout check's 422 with the file unchanged.
2. A null key on the dash line of the list's first item (`- verified: null`): the form refuses
   it with 422 and the file unchanged, and `_cut_nulls` refuses to cut it (M5 of MKC-440's
   mutation pass).
"""

from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from mkc.api.eval_sets import _cut_nulls
from tests.eval.e8_form_fixtures import TRIAGE, write_sets
from tests.eval.test_e8_form_api import _answer, _client, _file, _find, _items
from tests.eval.test_e8_form_one_verified_key import CHECK, ITEM, OPENED, strict_load

BLOCK = """\
- id: tr-dev-05
  split: dev
  text: 'Allgemeine Hinweise zu Messkonzepten mit einer Skizze der Zählerplätze.'
  label: true
  origin: drafted
  check: false
"""
"""`tr-dev-05`'s block in the triage fixture: an open drafted item."""

ANCHORED = TRIAGE.replace(CHECK, "  check: false\n  verified: &n null\n- id: tr-dev-06").replace(
    "  check: false\n- id: tr-dev-07", "  check: false\n  verified: *n\n- id: tr-dev-07"
)
"""Note 1: the answered item's null `verified` carries an anchor that `tr-dev-06` uses."""

FIRST_DASH = TRIAGE.replace(BLOCK, "").replace(
    "items:\n",
    "items:\n" + BLOCK.replace("- id: tr-dev-05\n", "- verified: null\n  id: tr-dev-05\n"),
)
"""Note 2: the open item first in the list, its null `verified` on the dash line."""


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def test_the_layouts_are_open_items() -> None:
    """Fixture guard: each layout loads strictly, holds `tr-dev-05` with a null `verified`,
    and differs from the triage fixture where the note says."""
    anchored = strict_load(ANCHORED)["items"]
    assert ANCHORED.count("&n null") == 1 and ANCHORED.count("*n") == 1
    assert [i["verified"] for i in anchored if i["id"] in (ITEM, "tr-dev-06")] == [None, None]
    first = strict_load(FIRST_DASH)["items"]
    assert first[0]["id"] == ITEM and first[0]["verified"] is None
    assert FIRST_DASH.split("items:\n", 1)[1].startswith("- verified: null\n  id: tr-dev-05\n")
    assert sorted(i["id"] for i in first) == sorted(i["id"] for i in strict_load(TRIAGE)["items"])


@pytest.mark.parametrize("layout", ["anchored", "first-dash"])
def test_a_layout_the_form_cannot_change_answers_422(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, layout: str
) -> None:
    """Both layouts answer 422 "layout check", never 500, and the file is unchanged."""
    raw = {"anchored": ANCHORED, "first-dash": FIRST_DASH}[layout].encode("utf-8")
    write_sets(tmp_path)
    _file(tmp_path, "triage").write_bytes(raw)
    client = _client(key, monkeypatch, tmp_path, raise_errors=False)
    version = _find(_items(client, key), "triage", ITEM)["version"]

    response = _answer(client, key, "triage", ITEM, False, version, opened_at=OPENED)

    assert response.status_code == 422, response.text
    assert "layout check" in response.json()["detail"]
    assert _file(tmp_path, "triage").read_bytes() == raw
    assert any(i["id"] == ITEM for i in _items(client, key))  # still open


@pytest.mark.parametrize("keys", [{"verified"}, {"verified", "answered_at", "opened_at"}])
def test_a_null_on_the_first_items_dash_line_is_not_cut(keys: set[str]) -> None:
    """Note 2 (M5): the cut would take the item's dash with it, so `_cut_nulls` refuses."""
    assert _cut_nulls(FIRST_DASH, ITEM, keys) is None
