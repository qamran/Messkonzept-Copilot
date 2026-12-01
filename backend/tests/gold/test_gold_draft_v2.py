"""MKC-30.14 (the user's rulings, 01.12.2026): one footnote rule and one inverter rule for gold.

- `backend/prompts/gold_draft.v2.md` holds rule A (footnotes) and rule B (`WR` wherever the
  inverter symbol is drawn, even without a legend label), and says `title` and
  `applications` are verbatim; v1 stays for the record. `PROMPT_VERSION` is v2, and a new
  drafted row records it.
- The Gold check's comparison matches marked footnotes by their marker (`footnotes[*1)]`,
  whitespace ignored); unmarked notes are compared as a set (`footnotes`).
"""

from pathlib import Path

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from tests.gold.conftest import GOLD_LEGEND, draft_payload
from tests.gold.test_gold_draft import TEXT, Recorder, custom_config

PROMPTS = Path(__file__).resolve().parents[2] / "prompts"


def _v2() -> str:
    return " ".join((PROMPTS / "gold_draft.v2.md").read_text(encoding="utf-8").split())


def test_the_v2_prompt_holds_the_footnote_rule() -> None:
    text = _v2()
    for phrase in (
        "One entry per marked footnote",
        "continuation lines",
        "marker",
        "*1)",
        "at the start, exactly as printed",
        "One entry per unmarked note paragraph",
        "Verbatim",
        "line breaks become single spaces",
        "Not footnotes",
        "Anwendung",
        "LBS line",
        "labels inside the drawing",
    ):
        assert phrase in text, phrase


def test_the_v2_prompt_holds_the_inverter_rule_and_keeps_v1s_legend_rule() -> None:
    text = _v2()
    assert "`WR`" in text and "inverter symbol" in text
    assert "even when the operator's legend has no WR label" in text
    assert (
        "any other legend label (a sensor, a control unit, a generator, a storage) is a "
        "component, never a meter" in text
    )
    assert "`title`" in text and "`applications`" in text and "verbatim" in text
    assert (PROMPTS / "gold_draft.v1.md").is_file(), "v1 stays for the record"


def test_a_new_draft_records_v2(gold_engine: Engine) -> None:
    from mkc.db.models import GoldItem
    from mkc.gold.draft import PROMPT_VERSION, draft_concept
    from mkc.gold.store import store_gold_draft

    assert PROMPT_VERSION == "gold_draft.v2"
    config = custom_config(gold="y/gold")
    recorder = Recorder(draft_payload())
    made = draft_concept(recorder.client(config), config, key="stromnetz-berlin:4.1", text=TEXT,
                         legend=GOLD_LEGEND)  # fmt: skip
    [sent] = recorder.model.seen
    system = next(m for m in sent if m.type == "system").content
    assert "One entry per marked footnote" in " ".join(system.split())
    with Session(gold_engine) as session, session.begin():
        store_gold_draft(session, made, split="test")
    with Session(gold_engine) as session:
        assert session.scalars(select(GoldItem)).one().draft_prompt == "gold_draft.v2"


def test_marked_footnotes_are_compared_by_marker() -> None:
    from mkc.gold.second import differences

    base = draft_payload()
    drafted = base | {"footnotes": ["*1) Erzeugung - mit Speicher", "*2) Wechselrichter",
                                    "Die Beladung erfolgt aus der Erzeugungsanlage."]}  # fmt: skip
    reordered = ["Die Beladung erfolgt  aus der\nErzeugungsanlage.", "*2) Wechselrichter",
                 "*1) Erzeugung\n- mit Speicher"]  # fmt: skip
    same = base | {"footnotes": reordered}
    assert differences(drafted, same) == []
    second = base | {"footnotes": ["*1) Erzeugung", "*3) Neu", "Eine andere Notiz."]}
    assert differences(drafted, second) == [
        {"path": "footnotes[*1)]", "value": "*1) Erzeugung"},
        {"path": "footnotes[*2)]", "value": None},
        {"path": "footnotes[*3)]", "value": "*3) Neu"},
        {"path": "footnotes", "value": ["Eine andere Notiz."]},
    ]
