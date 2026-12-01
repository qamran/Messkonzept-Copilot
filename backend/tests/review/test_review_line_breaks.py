"""MKC-30.19 (the user's report and ruling, 01.12.2026): long text keeps the user's line
breaks. A footnote whose `-` bullets the user put on their own lines is stored exactly as
typed through the verify API and the blind label API, and a reading that differs only in line
breaks or spaces is no difference for `mkc.gold.second.differences`."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import GoldItem
from mkc.harness.drafts import body_hash
from tests.extraction.validation import draft
from tests.review.desk import BLIND, admin, client

DOC = "a" * 64
KEY = "stromnetz-berlin:1.1"
TYPED = (
    "*1) Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei:\n"
    "- Anlagenzusammenfassungen nach KWKG\n"
    "- Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen"
)


def _payload(footnotes: list[str], **changes: Any) -> dict[str, Any]:
    body = draft(DOC, title="Konzept 1.1", codes=[]) | {"footnotes": footnotes}
    body.update(changes)
    return body


def _row(sessions: sessionmaker[Session], blind: bool) -> GoldItem:
    with sessions() as session:
        row = session.scalars(
            select(GoldItem).where(GoldItem.key == KEY, GoldItem.blind.is_(blind))
        ).one()
        session.expunge(row)
        return row


def test_the_verify_api_stores_line_breaks_as_typed(sessions: sessionmaker[Session]) -> None:
    one_line = _payload([" ".join(TYPED.split())])
    with sessions.begin() as session:
        session.add(GoldItem(kind="concept", key=KEY, split="test", blind=False,
                             drafted_by="meta:muse-wonder-1.0", payload=one_line))  # fmt: skip
    edited = _payload([TYPED], title="Erzeugungsanlage mit Speicher,\nÜberschusseinspeisung")
    headers = admin() | {"If-Match": f'"{body_hash(one_line)}"'}
    response = client().post(f"/api/review/gold/{KEY}", headers=headers, json={"payload": edited})
    assert response.status_code == 200, response.text
    stored = _row(sessions, blind=False).payload
    assert stored["footnotes"] == [TYPED]
    assert stored["title"] == "Erzeugungsanlage mit Speicher,\nÜberschusseinspeisung"


def test_the_blind_label_api_stores_line_breaks_as_typed(
    sessions: sessionmaker[Session], tmp_path: Any, monkeypatch: Any
) -> None:
    split = tmp_path / "split.yaml"
    split.write_text(f"test:\n- {KEY}\n", "utf-8")
    monkeypatch.setenv("MKC_GOLD_SPLIT_FILE", str(split))
    label = _payload([TYPED])
    response = client().post(f"{BLIND}/{KEY}", headers=admin(), json={"label": label})
    assert response.status_code == 200, response.text
    assert _row(sessions, blind=True).payload["footnotes"] == [TYPED]


def test_a_line_break_only_difference_is_no_difference() -> None:
    from mkc.gold.second import differences

    typed = _payload(
        [TYPED], title="Speicher mit\nErzeugung", applications=["PV-Anlagen\nmit Speicher"]
    )
    one_line = _payload([" ".join(TYPED.split())], title="Speicher mit Erzeugung",
                        applications=["PV-Anlagen mit Speicher"])  # fmt: skip
    assert differences(typed, one_line) == []
    assert differences(one_line, typed) == []
