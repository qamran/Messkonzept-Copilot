"""MKC-29 success criterion: the rendered source region is shown beside each draft.

`GET /api/review/{draft_id}/region` renders the region of the draft's item (its task's `page`
and `bbox`, as the segmenter gave them) from the document in the store, as a PNG. Admin only
(`test_review_api.py::test_non_admin_forbidden`). The DPI is the development agent's; the
test checks the page and the bbox through the image's proportions and its pixels.
"""

import io

from httpx import Response
from PIL import Image
from sqlalchemy.orm import Session, sessionmaker

from mkc.extraction.render import render_region
from tests.extraction.diagrams import BBOX, PLAIN_PAGE, PV_PAGE
from tests.review.desk import Desk, admin, client, region_path

WIDTH, HEIGHT = BBOX[2] - BBOX[0], BBOX[3] - BBOX[1]


def _png(response: Response) -> Image.Image:
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("image/png")
    return Image.open(io.BytesIO(response.content))


def test_the_region_of_each_draft_is_rendered(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    image = _png(client(desk.store).get(region_path(draft_id), headers=admin()))
    width, height = image.size
    assert abs(width / height - WIDTH / HEIGHT) < 0.02, image.size
    dpi = round(width * 72 / WIDTH)
    own = Image.open(io.BytesIO(render_region(desk.pdf, PV_PAGE, BBOX, dpi).png))
    other = Image.open(io.BytesIO(render_region(desk.pdf, PLAIN_PAGE, BBOX, dpi).png))
    if own.size == image.size:
        assert own.convert("RGB").tobytes() == image.convert("RGB").tobytes(), "the item's page"
    assert other.size != image.size or (
        other.convert("RGB").tobytes() != image.convert("RGB").tobytes()
    ), "not another concept's page"


def test_the_region_of_an_unknown_draft_is_not_found(sessions: sessionmaker[Session]) -> None:
    desk = Desk(sessions)
    draft_id, _ = desk.pending("Konzept 3")
    api = client(desk.store)
    assert api.get(region_path(draft_id + 1000), headers=admin()).status_code == 404
    _png(api.get(region_path(draft_id), headers=admin()))
