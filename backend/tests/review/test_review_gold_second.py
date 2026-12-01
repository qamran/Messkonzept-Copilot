"""MKC-30.12: `GET /api/review/gold` gives each drafted gold item its second opinion: the
second drafter and the fields where it reads differently (`mkc.gold.second.differences`), or
null. The blind list never shows a second opinion, and the extractor's drafts stay out."""

from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import GoldItem
from tests.extraction.validation import draft
from tests.review.desk import BLIND, admin, client, entries

GOLD = "/api/review/gold"
WONDER = "meta:muse-wonder-1.0"
HAIKU = "openrouter:anthropic/claude-haiku-5.5"
DOC = "a" * 64
SECOND_TITLE = "SECOND-OPINION-TITLE-55"


def test_the_gold_list_carries_the_second_opinions_differences(
    sessions: sessionmaker[Session],
) -> None:
    drafted = draft(DOC, title="Konzept 3", codes=[])
    second = draft(DOC, title=SECOND_TITLE, codes=[])
    with sessions.begin() as session:
        session.add_all([
            GoldItem(kind="concept", key="stromnetz-berlin:3", split="test", blind=False,
                     drafted_by=WONDER, payload=drafted, second_payload=second,
                     second_drafted_by=HAIKU),
            GoldItem(kind="concept", key="stromnetz-berlin:4", split="test", blind=False,
                     drafted_by=WONDER, payload=drafted),
            GoldItem(kind="concept", key="stromnetz-berlin:3", split="test", blind=True,
                     payload=None),
        ])  # fmt: skip
    api = client()
    listed = {e["key"]: e for e in entries(api.get(GOLD, headers=admin()))}
    assert listed["stromnetz-berlin:3"]["second_opinion"] == {
        "drafted_by": HAIKU,
        "differences": [{"path": "title", "value": SECOND_TITLE}],
        "payload": second,  # MKC-30.15: the page compares it with the user's current form
    }
    assert listed["stromnetz-berlin:3"]["payload"] == drafted, "the hint never fills the payload"
    assert listed["stromnetz-berlin:4"]["second_opinion"] is None
    blind = api.get(BLIND, headers=admin())
    assert blind.status_code == 200
    assert SECOND_TITLE not in blind.text and HAIKU not in blind.text
