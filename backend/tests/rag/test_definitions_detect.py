"""MKC-394 item 3 (decision 193): how a pure definitions list is told and when it ranks last.

Unit tests of `mkc.rag.answer.defined_terms` and `definitions_last`, no database.
"""

from mkc.rag.answer import defined_terms, definitions_last
from mkc.rag.retriever import RetrievedChunk

DEFINITIONS = (
    "§ 2 Begriffsbestimmungen\nIm Sinne dieses Gesetzes ist oder sind 1. Anschlussnehmer jede "
    "Person, 2. Zählpunkt der Punkt, an dem gemessen wird."
)


def chunk(chunk_id: int, text: str) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        score=1.0,
        source_ref=f"§ {chunk_id}",
        text=text,
        cosine=0.9,
    )


def test_a_definitions_list_names_its_terms() -> None:
    assert defined_terms(DEFINITIONS) == ["Anschlussnehmer", "Zählpunkt"]


def test_the_opening_words_alone_tell_a_list_without_the_heading() -> None:
    text = "§ 3 Allgemeines\nIm Sinne dieser Verordnung ist 1. Messstelle die Gesamtheit, 2. Netz."
    assert defined_terms(text) == ["Messstelle", "Netz"]


def test_a_specific_absatz_is_no_definitions_list() -> None:
    text = (
        "§ 14a Steuerbare Verbrauchseinrichtungen\n(2) Für jede Anlage nach Nr. 2 der Anlage gilt "
        "Modul 2. Die Messung erfolgt getrennt."
    )
    assert defined_terms(text) == []


def test_one_numbered_item_is_no_list() -> None:
    assert (
        defined_terms("§ 2 Begriffsbestimmungen\nIm Sinne dieses Gesetzes ist 1. Netz das Netz.")
        == []
    )


def test_a_list_moves_behind_unless_the_query_names_a_term() -> None:
    lst, specific, other = (
        chunk(2, DEFINITIONS),
        chunk(9, "§ 9 Messung\n(1) Text."),
        chunk(5, "§ 5\n(1) Mehr."),
    )

    assert definitions_last([lst, specific, other], "Stromspeicher") == [specific, other, lst]
    assert definitions_last([lst, specific], "Was sind Zählpunkte?") == [lst, specific]
    assert definitions_last([specific, lst], "Zählpunkt") == [specific, lst]


def test_a_term_inside_a_longer_query_word_is_not_named() -> None:
    """Every legal-reasons query opens "Messstellenbetrieb Messkonzept": a list defining
    "Messstelle" is not named by it (only the term with a short inflection ending is)."""
    from mkc.rag.answer import legal_query
    from tests.advisor.scenarios import C4, facts, pv

    lst = chunk(2, "§ 2 Begriffsbestimmungen\nIm Sinne dieses Gesetzes ist 1. Messstelle die "
                "Gesamtheit, 2. Netz das Netz.")  # fmt: skip
    specific = chunk(9, "§ 9 Messung\n(1) Ein Stromspeicher wird getrennt gemessen.")
    query = legal_query(facts(pv=pv(), battery={"present": True}), concept=C4)

    assert definitions_last([lst, specific], query) == [specific, lst], query
    assert definitions_last([lst, specific], "Welche Messstellen gibt es?") == [lst, specific]
