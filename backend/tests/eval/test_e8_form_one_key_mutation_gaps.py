"""MKC-440 mutation pass (test agent): gap tests for the survivors that matter.

M7 (`_cut_nulls` without the "key and value on one line" check) survived: a null `verified`
whose value sits on the next line, with a comment after the key, was cut and the comment
lost. The form refuses such a line instead (decision 169: a null line that holds anything
else is refused rather than cut).
"""

from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.eval.e8_form_fixtures import TRIAGE, write_sets
from tests.eval.test_e8_form_api import _answer, _client, _file, _find, _items
from tests.eval.test_e8_form_one_verified_key import CHECK, ITEM, OPENED, strict_load


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def test_a_null_on_the_next_line_after_a_commented_key_is_refused(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    text = TRIAGE.replace(
        CHECK, "  check: false\n  verified:  # ask the user\n    ~\n- id: tr-dev-06"
    )
    assert text != TRIAGE
    assert strict_load(text)["items"][4]["verified"] is None  # still an open item
    raw = text.encode("utf-8")
    write_sets(tmp_path)
    _file(tmp_path, "triage").write_bytes(raw)
    client = _client(key, monkeypatch, tmp_path)
    version = _find(_items(client, key), "triage", ITEM)["version"]

    response = _answer(client, key, "triage", ITEM, False, version, opened_at=OPENED)

    assert response.status_code == 422, response.text
    assert "layout check" in response.json()["detail"]
    assert _file(tmp_path, "triage").read_bytes() == raw
