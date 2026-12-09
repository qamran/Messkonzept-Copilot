"""MKC-616 (the user, 09.12.2026: "/eval/sets: why does this contain nothing"): the form says
what is in the sets, not only the open disagreements. `GET /api/eval/sets` lists the four
sets in `SET_NAMES` order, each with `set`, `items`, `derived`, `drafted`, `answered` (a
`verified` value given) and `open` (its disagreements, what the form asks). Admin only; 503
where the sets are not available, as the other routes.
"""

from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from mkc.eval.e8_sets import SET_NAMES, disagreements, load_set
from tests.eval.e8_form_fixtures import write_sets
from tests.eval.test_e8_form_api import _admin, _client, key, repo_sets_untouched

__all__ = ["key", "repo_sets_untouched"]

SUMMARY = "/api/eval/sets"


def test_each_set_is_summed_up(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = write_sets(tmp_path)
    response = _client(key, monkeypatch, root).get(SUMMARY, headers=_admin(key))
    assert response.status_code == 200, response.text
    body = response.json()
    assert [s["set"] for s in body] == list(SET_NAMES)
    for row in body:
        labelled = load_set(root / "e8" / f"{row['set']}.yaml")
        items = labelled.items
        assert row["items"] == len(items)
        assert row["derived"] == sum(i.origin == "derived" for i in items)
        assert row["drafted"] == sum(i.origin == "drafted" for i in items)
        assert row["answered"] == sum(i.verified is not None for i in items)
        assert row["open"] == len(disagreements(labelled))
    assert sum(r["open"] for r in body) == 5


def test_it_is_admin_only_and_503_without_the_sets(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    api = _client(key, monkeypatch, tmp_path / "missing", raise_errors=False)
    assert api.get(SUMMARY, headers=_admin(key)).status_code == 503
    assert api.get(SUMMARY).status_code == 401


def test_a_sets_items_can_be_read(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """MKC-616 (the user, 09.12.2026: "can i see the details ... is this just a stats page"):
    `GET /api/eval/sets/{set}/items` lists the set's items in file order: `id`, `split`,
    `text`, `label`, `fact`, `origin`, `check`, `verified` and `question` (what the model is
    asked about the item); 404 for an unknown set."""
    root = write_sets(tmp_path)
    api = _client(key, monkeypatch, root, raise_errors=False)
    response = api.get(f"{SUMMARY}/stated/items", headers=_admin(key))
    assert response.status_code == 200, response.text
    body = response.json()
    items = load_set(root / "e8" / "stated.yaml").items
    assert [i["id"] for i in body] == [i.id for i in items]
    first = body[0]
    assert set(first) >= {"id", "split", "text", "label", "fact", "origin", "check", "verified",
                          "question"}  # fmt: skip
    assert (first["text"], first["label"], first["fact"]) == (
        items[0].text, items[0].label, items[0].fact)  # fmt: skip
    assert first["question"]
    assert api.get(f"{SUMMARY}/nope/items", headers=_admin(key)).status_code == 404
    assert api.get(f"{SUMMARY}/stated/items").status_code == 401
