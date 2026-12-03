"""MKC-52 (E7, feature 74): the retrieval and grounding metrics as pure functions.

Coordinator ruling 2: precision@k and recall@k for hybrid vs vector-only vs keyword-only
retrieval, and faithfulness, answer relevancy and context precision as our own code (no
RAGAs package). Pinned interface, `mkc.eval.e7`:

- `K_VALUES == (1, 3, 5)` (5 is "ask why"'s `WHY_K`, 3 the legal reasons' `LEGAL_K`);
  `MODES == mkc.rag.retriever.MODES`.
- A retrieved passage and a gold passage are compared by their key, `(source_id,
  source_ref)` (the corpus document's id and the chunk's reference): never by `source_ref`
  alone, which two laws share (`§ 3 Abs. 1`).
- `precision_at_k(retrieved, gold, k) -> float | None`: the retrieved items among the first
  `k` whose key is gold, divided by `k` (also when fewer than `k` came back). Two chunks of
  one gold passage both count. None when `gold` is empty (the question is not scored).
- `recall_at_k(retrieved, gold, k) -> float | None`: the distinct gold keys among the first
  `k`, divided by the number of gold keys; None when `gold` is empty.
- Both refuse `k < 1` with `ValueError`.
- `context_precision(verdicts) -> float | None`: the judge's "useful" verdict per retrieved
  context, in rank order; sum over the useful ranks i of (useful among the first i) / i,
  divided by the number of useful contexts. 0.0 when none is useful, None when there is no
  context.
"""

import pytest

A = ("msbg", "§ 29 Abs. 1")
B = ("msbg", "§ 3 Abs. 1")
SAME_REF_OTHER_LAW = ("enwg-14a", "§ 3 Abs. 1")
X = ("msbg", "§ 1 Abs. 1")


def test_k_values_and_modes() -> None:
    from mkc.eval import e7
    from mkc.rag.retriever import MODES

    assert e7.K_VALUES == (1, 3, 5)
    assert e7.MODES == MODES == ("hybrid", "vector", "keyword")


@pytest.mark.parametrize(
    ("retrieved", "k", "precision", "recall"),
    [
        ([A, B, X], 1, 1.0, 0.5),
        ([A, B, X], 3, 2 / 3, 1.0),
        ([X, A, A], 3, 2 / 3, 0.5),  # two chunks of one gold passage
        ([A], 3, 1 / 3, 0.5),  # fewer than k came back: still divided by k
        ([], 5, 0.0, 0.0),
        ([X, X, X, A, B], 3, 0.0, 0.0),  # gold below the cut
        ([X, X, X, A, B], 5, 0.4, 1.0),
    ],
)
def test_precision_and_recall_at_k(
    retrieved: list[tuple[str, str]], k: int, precision: float, recall: float
) -> None:
    from mkc.eval.e7 import precision_at_k, recall_at_k

    gold = {A, B}
    assert precision_at_k(retrieved, gold, k) == pytest.approx(precision)
    assert recall_at_k(retrieved, gold, k) == pytest.approx(recall)


def test_a_passage_matches_by_source_and_reference_not_by_reference_alone() -> None:
    from mkc.eval.e7 import precision_at_k, recall_at_k

    assert precision_at_k([SAME_REF_OTHER_LAW], {B}, 1) == 0.0
    assert recall_at_k([SAME_REF_OTHER_LAW], {B}, 1) == 0.0


def test_a_question_without_gold_is_not_scored() -> None:
    from mkc.eval.e7 import precision_at_k, recall_at_k

    assert precision_at_k([A, B], set(), 3) is None
    assert recall_at_k([A, B], set(), 3) is None


@pytest.mark.parametrize("k", [0, -1])
def test_k_below_one_is_refused(k: int) -> None:
    from mkc.eval.e7 import precision_at_k, recall_at_k

    with pytest.raises(ValueError):
        precision_at_k([A], {A}, k)
    with pytest.raises(ValueError):
        recall_at_k([A], {A}, k)


@pytest.mark.parametrize(
    ("verdicts", "expected"),
    [
        ([True, False, True], (1 / 1 + 2 / 3) / 2),
        ([False, True], (1 / 2) / 1),
        ([True, True, True], 1.0),
        ([False, False, True, True], (1 / 3 + 2 / 4) / 2),
        ([False, False], 0.0),
    ],
)
def test_context_precision(verdicts: list[bool], expected: float) -> None:
    from mkc.eval.e7 import context_precision

    assert context_precision(verdicts) == pytest.approx(expected)


def test_context_precision_without_a_context_is_none() -> None:
    from mkc.eval.e7 import context_precision

    assert context_precision([]) is None
