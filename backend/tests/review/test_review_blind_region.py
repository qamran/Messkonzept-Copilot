"""MKC-29 (development agent; coordinator Q6): the blind screen shows the source region.

A blind key has no draft (the 5 pinned MKC-25 keys), so the region comes from the key:
`GET /api/review/blind/{key}/region` segments the operator's latest edition and renders the
concept whose number is the key's (`stromnetz-berlin:3` is concept 3). Admin only; a key whose
concept the document lacks is 404. It shows the PDF, never a draft.
"""

import io

from PIL import Image
from sqlalchemy.orm import Session, sessionmaker

from tests.review.desk import Desk, admin, client, token

KEY = "stromnetz-berlin:3"


def _path(key: str) -> str:
    return f"/api/review/blind/{key}/region"


def test_the_blind_screen_gets_the_keys_region(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    api = client(desk.store)
    response = api.get(_path(KEY), headers=admin())
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("image/png")
    width, height = Image.open(io.BytesIO(response.content)).size
    assert width > 100 and height > 100
    assert api.get(_path("stromnetz-berlin:99"), headers=admin()).status_code == 404
    assert api.get(_path("unknown-operator:3"), headers=admin()).status_code == 404


def test_the_blind_region_is_admin_only(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    api = client(desk.store)
    member = {"Authorization": f"Bearer {token('member')}"}
    assert api.get(_path(KEY), headers=member).status_code == 403
    assert api.get(_path(KEY)).status_code == 401
