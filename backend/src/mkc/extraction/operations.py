"""`fetch_document` and `segment_document` as run-level operations (MKC-21.5, design 8.1),
and `extract_text`, `extract_tables` (MKC-22.3) and `render_region` (MKC-23.2) as item
tools.

Harness code calls the run-level operations through the registry in the `run` context, so
they get its argument validation, error results and tracing; the model never sees them. The
item tools read the PDF from the store by the item's document hash (`ToolEnv`), never by a
model argument, and return plain JSON, which the tool cache stores (decision 56).
`default_registry` makes all five real when it gets a `DocumentOps`. `render_region` puts its
PNG into the same store and returns its ref (`image_ref`, for `read_diagram` in MKC-26).
"""

import math
from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

from mkc.config import get_settings
from mkc.db.models import Item
from mkc.extraction import diagram
from mkc.extraction import legend as legend_module
from mkc.extraction.fetch import Getter, document_by_hash, fetch_document
from mkc.extraction.legend import Legend
from mkc.extraction.operators import OperatorConfig
from mkc.extraction.render import RegionOutsidePage, render_region
from mkc.extraction.segment import segment_document
from mkc.extraction.tables import extract_tables
from mkc.extraction.text import fields_of, page_lines, read_page
from mkc.harness.blobs import PREFIX, BlobStore
from mkc.harness.cache import ToolCache
from mkc.harness.loop import charge
from mkc.harness.tools import ToolEnv, ToolRefused
from mkc.models.client import ModelClient, TraceScope
from mkc.models.types import Message

PNG_MAGIC = b"\x89PNG"
LEGEND_VERSION = "legend.v1"
"""The legend's cache key in `tool_cache`; raise it when `extract_legend` changes."""


class UnknownDocument(LookupError):
    """No fetched edition has this document hash."""


class DocumentOps:
    """What the two operations need: the database, the blob store, and (for tests) the
    getter and the operator list."""

    def __init__(
        self,
        sessions: sessionmaker[Session],
        store: BlobStore,
        *,
        get: Getter | None = None,
        operators: dict[str, OperatorConfig] | None = None,
        render_max_dpi: int | None = None,
        render_max_pixels: int | None = None,
        vision: ModelClient | None = None,
    ) -> None:
        self.sessions = sessions
        self.store = store
        self.get = get
        """None: `http_get`, every redirect hop held to the operator's `allowed_hosts`."""
        self.operators = operators
        self.render_max_dpi = render_max_dpi
        """None: the setting `render_max_dpi` (`MKC_RENDER_MAX_DPI`), read at each render."""
        self.render_max_pixels = render_max_pixels
        """None: the setting `render_max_pixels` (`MKC_RENDER_MAX_PIXELS`), read at each render."""
        self.vision = vision
        """The client of `read_diagram`'s vision call (role `extract_vision`); `execute_run`
        gives it the run's client when it is None (MKC-26)."""

    def with_vision(self, client: ModelClient) -> "DocumentOps":
        """A copy whose `read_diagram` calls `client`."""
        copy = DocumentOps(self.sessions, self.store, get=self.get, operators=self.operators,
                           render_max_dpi=self.render_max_dpi,
                           render_max_pixels=self.render_max_pixels, vision=client)  # fmt: skip
        return copy

    def fetch(self, args: BaseModel, env: ToolEnv) -> dict[str, Any]:
        doc = fetch_document(
            str(args.model_dump()["operator_id"]), sessions=self.sessions, store=self.store,
            get=self.get, operators=self.operators,
        )  # fmt: skip
        return {
            "operator_id": doc.operator_id,
            "url": doc.url,
            "sha256": doc.sha256,
            "fetched_at": doc.fetched_at.isoformat(),
            "page_count": doc.page_count,
            "edition": doc.edition,
            "new_edition": doc.new_edition,
        }

    def segment(self, args: BaseModel, env: ToolEnv) -> dict[str, Any]:
        sha256 = str(args.model_dump()["document_hash"])
        with self.sessions() as session:
            doc = document_by_hash(session, sha256)
        if doc is None:
            raise UnknownDocument(f"no fetched document with hash {sha256}")
        regions = segment_document(doc, store=self.store)
        return {
            "operator_id": doc.operator_id,
            "edition": doc.edition,
            "regions": [
                {"page": r.page, "bbox": list(r.bbox), "number_hint": r.number_hint}
                for r in regions
            ],
        }

    def extract_text(self, args: BaseModel, env: ToolEnv) -> dict[str, Any]:
        values = args.model_dump()
        fields = read_page(self._pdf(env), int(values["page"]), values.get("bbox"))
        return fields.model_dump(mode="json")

    def extract_tables(self, args: BaseModel, env: ToolEnv) -> list[dict[str, Any]]:
        rows = extract_tables(self._pdf(env), args.model_dump()["kind"])
        return [r.model_dump(mode="json") for r in rows]

    def render_region(self, args: BaseModel, env: ToolEnv) -> dict[str, Any]:
        """The region as a PNG in `store`. Refused with `invalid_args`, and nothing stored,
        for a DPI over the cap, a bitmap over the pixel cap (MKC-26), a page past the end or a
        bbox off the page."""
        values = args.model_dump()
        page, dpi = int(values["page"]), int(values["dpi"])
        x0, top, x1, bottom = (float(v) for v in values["bbox"])
        cap = self.render_max_dpi or get_settings().render_max_dpi
        if dpi > cap:
            raise ToolRefused("invalid_args", f"dpi {dpi} is over the cap of {cap}")
        pixels = math.ceil((x1 - x0) * dpi / 72) * math.ceil((bottom - top) * dpi / 72)
        max_pixels = self.render_max_pixels or get_settings().render_max_pixels
        if pixels > max_pixels:
            raise ToolRefused(
                "invalid_args",
                f"{pixels} pixels at {dpi} dpi is over the cap of {max_pixels} pixels",
            )
        try:
            image = render_region(self._pdf(env), page, (x0, top, x1, bottom), dpi)
        except RegionOutsidePage as error:
            raise ToolRefused("invalid_args", str(error)) from error
        ref = self.store.put(image.png)
        return {"image_ref": ref, "media_type": "image/png", "width": image.width,
                "height": image.height}  # fmt: skip

    def read_diagram(self, args: BaseModel, env: ToolEnv) -> dict[str, Any]:
        """One vision call on a PNG `render_region` stored, with the document's legend and
        the item's page text (MKC-26, decision 91). The legend is the harness's: extracted once
        per document hash and cached in `tool_cache`; the model can't name or change it."""
        ref = str(args.model_dump()["image_ref"])
        png = self._png(ref)
        if self.vision is None:
            raise RuntimeError("read_diagram has no vision client (DocumentOps(vision=...))")
        pdf = self._pdf(env)
        legend = self._legend(env, pdf)
        with self.sessions() as session:
            item = session.get(Item, env.item_id) if env.item_id is not None else None
            task: dict[str, Any] = dict(item.task) if item is not None else {}
            doc = document_by_hash(session, str(env.document_hash))
            operator_id = doc.operator_id if doc is not None else str(task.get("operator_id"))
            examples = diagram.select_examples(session, operator_id)
        lines, footnotes = _page_text(pdf, task)
        prompt = diagram.load_prompt()
        messages = [
            Message(role="system", content=prompt.system),
            Message(role="user", content=diagram.user_text(prompt, legend, footnotes, examples)),
        ]
        scope = None if env.item_id is None else TraceScope(env.run_id, env.item_id, env.step)
        read = diagram.read_image(self.vision, png, messages, scope=scope, charge=charge)
        findings = diagram.check(read, legend, lines, footnotes)
        return diagram.result(read, findings, legend, len(examples))

    def _png(self, ref: str) -> bytes:
        """The stored PNG of `ref`; refused when it is no stored PNG (a made-up ref, the PDF)."""
        try:
            data = self.store.get(ref) if ref.startswith(PREFIX) else None
        except KeyError:
            data = None
        if data is None or not data.startswith(PNG_MAGIC):
            raise ToolRefused(
                "invalid_args", f"{ref[:80]!r} is no rendered image: call render_region first"
            )
        return data

    def _legend(self, env: ToolEnv, pdf: bytes) -> Legend:
        """The document's legend, from `tool_cache` or extracted (and stored) once."""
        cache = ToolCache(self.sessions, LEGEND_VERSION)
        digest = str(env.document_hash)
        hit = cache.get("extract_legend", {}, digest)
        if hit is not None:
            return Legend.model_validate(hit.data)
        legend = legend_module.extract_legend(pdf)
        cache.put("extract_legend", {}, digest, legend.model_dump(mode="json"))
        return legend

    def _pdf(self, env: ToolEnv) -> bytes:
        if env.document_hash is None:
            raise UnknownDocument("the item has no document hash")
        return self.store.get(PREFIX + env.document_hash)


def _page_text(pdf: bytes, task: dict[str, Any]) -> tuple[list[str], list[str]]:
    """The text lines and footnotes of the item's region (its task's page and bbox)."""
    page = task.get("page")
    if not isinstance(page, int):
        return [], []
    bbox = task.get("bbox")
    region = tuple(float(v) for v in bbox) if isinstance(bbox, list) and len(bbox) == 4 else None
    lines = page_lines(pdf, page, region)  # type: ignore[arg-type]
    return [ln.text for ln in lines], fields_of(lines).footnotes
