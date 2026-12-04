"""MKC-394 item 1 (decision 191): the development agent's own cases for `mkc.rag.excerpt`."""

from mkc.rag.excerpt import ELLIPSIS, GAP, MAX_EXCERPT_CHARS, excerpt, sentences

FILLER = "Der Betreiber veröffentlicht die Bedingungen in einer leicht zugänglichen Form."


def test_a_number_ends_a_sentence_but_a_list_number_does_not() -> None:
    assert sentences("Es gilt Modul 2. Die Messung erfolgt getrennt.") == [
        "Es gilt Modul 2.",
        "Die Messung erfolgt getrennt.",
    ]
    listed = "Im Sinne dieses Gesetzes sind 1. Netz das Netz, 2. Zählpunkt der Punkt."
    assert sentences(listed) == [listed]


def test_a_date_does_not_end_a_sentence() -> None:
    text = "Die Pflicht gilt ab dem 1. Januar 2025 für jede Anlage."
    assert sentences(text) == [text]


def test_abbreviations_stay_inside_their_sentence() -> None:
    text = "Nach § 14a Abs. 1 Nr. 2 gilt z. B. die Steuerung. Der Rest folgt."
    assert sentences(text) == [
        "Nach § 14a Abs. 1 Nr. 2 gilt z. B. die Steuerung.",
        "Der Rest folgt.",
    ]


def test_non_adjacent_sentences_are_joined_with_the_gap() -> None:
    text = "§ 1 Zweck\n" + " ".join(
        ["Ein Stromspeicher wird gemessen.", *[FILLER] * 6, "Der Stromspeicher speist ein."]
    )

    found = excerpt(text, "Stromspeicher")

    assert found == "Ein Stromspeicher wird gemessen." + GAP + "Der Stromspeicher speist ein."


def test_a_weak_match_is_left_out() -> None:
    text = "§ 1 Zweck\n" + " ".join(
        ["Die Wärmepumpe nach Modul 2 wird getrennt gemessen.", *[FILLER] * 6, "Die Messung."]
    )

    assert excerpt(text, "Wärmepumpe Modul getrennte Messung") == (
        "Die Wärmepumpe nach Modul 2 wird getrennt gemessen."
    )


def test_a_window_marks_both_cuts_and_holds_the_bound() -> None:
    words = " ".join(f"Wort{n}" for n in range(200))
    text = "§ 2 Begriffe\n" + words + " Zählpunkt " + words + "."

    found = excerpt(text, "Zählpunkt")

    assert len(found) <= MAX_EXCERPT_CHARS
    assert found.startswith(ELLIPSIS + " ") and found.endswith(" " + ELLIPSIS)
    assert "Zählpunkt" in found


def test_a_text_without_a_heading_line_is_split_too() -> None:
    text = " ".join([*[FILLER] * 6, "Ein Stromspeicher wird gemessen."])

    assert excerpt(text, "Stromspeicher") == "Ein Stromspeicher wird gemessen."
