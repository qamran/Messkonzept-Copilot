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
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

from mkc.config import get_settings
from mkc.db.models import Item
from mkc.extraction import diagram, infer, validate
from mkc.extraction import legend as legend_module
from mkc.extraction.fetch import Getter, document_by_hash, fetch_document
from mkc.extraction.legend import Legend
from mkc.extraction.new_netz import read_new_netz_page
from mkc.extraction.operators import OperatorConfig
from mkc.extraction.render import RegionOutsidePage, render_region, rendered_from
from mkc.extraction.segment import segment_document
from mkc.extraction.tables import extract_tables
from mkc.extraction.text import TextFields, page_lines, read_page
from mkc.harness.blobs import PREFIX, BlobStore
from mkc.harness.cache import ToolCache
from mkc.harness.drafts import item_operator, stamp_source
from mkc.harness.loop import charge
from mkc.harness.tools import ToolEnv, ToolRefused
from mkc.models.client import ModelClient, TraceScope
from mkc.models.types import Message
from mkc.reference.lbs import load_lbs

PNG_MAGIC = b"\x89PNG"
LEGEND_VERSION = "legend.v1"
"""The legend's cache key in `tool_cache`; raise it when `extract_legend` changes."""
TABLES_VERSION = "tables.v2"
"""The cache key of the LBS and meter-tech rows for `validate_draft`; raise it when
`extract_tables` changes (v2, MKC-655: rows carry `bands`)."""


TEXT_READERS: dict[str, Callable[..., TextFields]] = {"new-netz": read_new_netz_page}
"""The page reader per operator id (MKC-56, decision 232) of `extract_text`, the region of
`validate_draft` and `check_draft`, and the footnotes of `read_diagram` (MKC-535, decision
261); any other operator, or a document hash with no row: `read_page`."""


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
        self._operator_ids: dict[str, str] = {}
        """The operator of each document hash looked up so far (MKC-535, ruling A2-16-5); a
        hash with no document row is not kept, so a later fetch is read with its own reader."""

    def with_vision(self, client: ModelClient) -> "DocumentOps":
        """A copy whose `read_diagram` calls `client`."""
        copy = DocumentOps(self.sessions, self.store, get=self.get, operators=self.operators,
                           render_max_dpi=self.render_max_dpi,
                           render_max_pixels=self.render_max_pixels, vision=client)  # fmt: skip
        copy._operator_ids = self._operator_ids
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
        values, pdf = args.model_dump(), self._pdf(env)
        bbox = values.get("bbox")  # a list since MKC-633; the reader caches by a tuple
        fields = self._reader(env)(pdf, int(values["page"]), None if bbox is None else tuple(bbox))
        return fields.model_dump(mode="json", exclude=None if fields.formulas else {"formulas"})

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
        png = self._png(ref, env)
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
        lines, footnotes = _page_text(pdf, task, self._reader(env))
        diagram.load_prompt()  # the file must be readable, as before MKC-595.14
        prompt = diagram.resolve(self.vision, diagram.PROMPT_ID)
        messages = [
            Message(role="system", content=prompt.system),
            Message(role="user", content=diagram.user_text(prompt, legend, footnotes, examples)),
        ]
        scope = None if env.item_id is None else TraceScope(env.run_id, env.item_id, env.step)
        read = diagram.read_image(
            self.vision, png, messages, scope=scope, charge=charge, prompt_version=prompt.version
        )
        findings = diagram.check(read, legend, lines, footnotes)
        return diagram.result(read, findings, legend, len(examples), prompt.version)

    def validate_draft(self, args: BaseModel, env: ToolEnv) -> dict[str, Any]:
        """Rules (a) to (e) on the draft (MKC-28, decision 93), and the LBS inference when it
        states no code or the document prints none for the concept (decision 94). The region
        and the concept number come from the item, never from the draft."""
        return self._validate(dict(args.model_dump()["draft"]), env, infer_lbs=True)

    def check_draft(
        self, body: dict[str, Any], env: ToolEnv, task: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """`validate_draft`'s code-only rules, with no inference call (MKC-29): the review
        queue shows them for each draft, and an approval or edit is checked against them.
        `candidates` stays empty; `inferred_not_candidate` is still checked. `task` names the
        region instead of the item's task: an imported record has no item (MKC-288,
        decision 140 (1))."""
        return self._validate(body, env, infer_lbs=False, task=task)

    def _validate(
        self,
        body: dict[str, Any],
        env: ToolEnv,
        *,
        infer_lbs: bool,
        task: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self.sessions() as session:
            if task is None:
                item = session.get(Item, env.item_id) if env.item_id is not None else None
                task = dict(item.task) if item is not None else {}
            operator = item_operator(session, env.document_hash, task)
        # The harness owns `source.document` and `operator` (decisions 319 and 327): the body
        # is checked as `save_draft` would store it; a draft without the hash is no error.
        draft, errors = validate.schema_errors(stamp_source(body, env.document_hash, operator))
        if draft is None:
            return {"valid": False, "errors": errors, "warnings": [], "candidates": []}
        pdf = self._pdf(env)
        region = validate.read_region(pdf, task, self._reader(env))
        rows = self._cached(env, "extract_tables", {"kind": "lbs"}, TABLES_VERSION,
                            lambda: [r.model_dump(mode="json")
                                     for r in extract_tables(pdf, "lbs")])  # fmt: skip
        printed = set(region.stated) | {
            str(r["code"]) for r in rows if env.concept_key in r.get("concepts", [])
        }
        structures = {s.code: s for s in load_lbs()}
        errors, warnings = validate.label_findings(draft, region, self._legend(env, pdf))
        errors += validate.repeated_label_errors(draft)
        errors += validate.lbs_errors(draft, printed, structures)
        wiring_errors, wiring_warnings = validate.wiring(draft)
        errors += wiring_errors
        warnings += wiring_warnings
        warnings += validate.summenzaehler_warnings(draft, region)
        meter_rows = self._cached(env, "extract_tables", {"kind": "meter_tech"}, TABLES_VERSION,
                                  lambda: [r.model_dump(mode="json")
                                           for r in extract_tables(pdf, "meter_tech")])  # fmt: skip
        bands = {
            str(b) for r in meter_rows if env.concept_key in r.get("concepts", [])
            for b in r.get("bands", []) if b
        }  # fmt: skip
        warnings += validate.band_warnings(draft, bands)
        fitting = []
        if not wiring_errors:
            warnings += validate.topology_warnings(draft, structures)
            fitting = [s for s in structures.values() if validate.fitting(draft, s)]
        report: dict[str, Any] = {"printed_lbs": sorted(printed)}
        candidates: list[infer.LbsCandidate] = []
        stated = any(e.provenance == "stated" for e in draft.lbs)
        if infer_lbs and fitting and not (stated and printed):
            if self.vision is None:
                raise RuntimeError("validate_draft has no model client (DocumentOps(vision=...))")
            scope = None if env.item_id is None else TraceScope(env.run_id, env.item_id, env.step)
            candidates, failed = infer.infer_lbs(self.vision, draft, fitting, scope=scope,
                                                 charge=charge)  # fmt: skip
            warnings += failed
            report["prompt_version"] = self.vision.prompt(infer.PROMPT_ID).version
        codes = {s.code for s in fitting}
        errors += [
            validate.finding("inferred_not_candidate", f"{code} is inferred but none of the"
                             f" candidates {sorted(codes)}", lbs=code)
            for code in dict.fromkeys(e.code for e in draft.lbs if e.provenance == "inferred")
            if code not in codes
        ]  # fmt: skip
        return {"valid": not errors, "errors": errors, "warnings": warnings,
                "candidates": infer.as_json(candidates), **report}  # fmt: skip

    def _cached(
        self, env: ToolEnv, tool: str, key: dict[str, Any], version: str, make: Callable[[], Any]
    ) -> Any:
        """`make()`'s JSON result for the item's document, from `tool_cache` or made (and
        stored) once."""
        cache = ToolCache(self.sessions, version)
        digest = str(env.document_hash)
        hit = cache.get(tool, key, digest)
        if hit is not None:
            return hit.data
        data = make()
        cache.put(tool, key, digest, data)
        return data

    def _png(self, ref: str, env: ToolEnv) -> bytes:
        """The stored PNG of `ref`; refused when it is no render of the item's own document
        (a made-up ref, the PDF, another document's render; MKC-28)."""
        try:
            data = self.store.get(ref) if ref.startswith(PREFIX) else None
        except KeyError:
            data = None
        if (
            data is None
            or not data.startswith(PNG_MAGIC)
            or rendered_from(data) != env.document_hash
        ):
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

    def _reader(self, env: ToolEnv) -> validate.Reader:
        """The page reader of the document's operator (`TEXT_READERS`), its operator looked up
        once per document hash; `read_page` for a hash with no document row."""
        digest = str(env.document_hash)
        if digest not in self._operator_ids:
            with self.sessions() as session:
                doc = document_by_hash(session, digest)
            if doc is None:
                return read_page
            self._operator_ids[digest] = doc.operator_id
        return TEXT_READERS.get(self._operator_ids[digest], read_page)

    def _pdf(self, env: ToolEnv) -> bytes:
        if env.document_hash is None:
            raise UnknownDocument("the item has no document hash")
        return self.store.get(PREFIX + env.document_hash)


def _page_text(
    pdf: bytes, task: dict[str, Any], reader: validate.Reader = read_page
) -> tuple[list[str], list[str]]:
    """The text lines of the item's region (its task's page and bbox) and the footnotes
    `reader`, the operator's own text reader, finds there (MKC-535, decision 261)."""
    page = task.get("page")
    if not isinstance(page, int):
        return [], []
    bbox = task.get("bbox")
    region = tuple(float(v) for v in bbox) if isinstance(bbox, list) and len(bbox) == 4 else None
    lines = page_lines(pdf, page, region)  # type: ignore[arg-type]
    return [ln.text for ln in lines], reader(pdf, page, region).footnotes
