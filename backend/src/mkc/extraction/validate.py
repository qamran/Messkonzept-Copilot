"""`validate_draft`'s rules (MKC-28, feature 38, design 8.1; decision 93).

Code checks a draft against the item's region text, the document's legend and LBS table, and
the LBS structures of the Codeliste. No model is involved here; the LBS inference
(`mkc.extraction.infer`) only writes the rationales of the candidates this module computes.

Errors (the draft contradicts the document or itself):

- `schema`: the draft is no `MesskonzeptDraft` (then no other rule runs);
- `label_not_in_text`: a meter label, or a component's kind, that the region does not print
  (the diagram labels are text in the PDF, so a missing one is a misread; coordinator Q2);
- `lbs_invalid`: a stated code fails the check digit or is no structure of the Codeliste;
- `lbs_not_printed`: a stated code the region's `LBS` bullets and the LBS table row of the
  item's own concept number (Q3) do not print, spaces ignored;
- `dangling_upstream`, `dangling_attached_to`, `upstream_cycle`, and `root_count` for a
  topology without a meter at the grid connection;
- `inferred_not_candidate`: an `inferred` code that is none of the candidates.

Warnings (a review flag): `root_count` for two or more meters at the grid connection (Q4);
`topology_lbs_mismatch`: the topology does not fit a stated code's object composition;
`summenzaehler_missing`: the region names a Summenzähler and no meter has that purpose.
"""

import io
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import pdfplumber
from pydantic import ValidationError

from mkc.extraction.diagram import KIND_WORDS
from mkc.extraction.draft import MesskonzeptDraft, Meter
from mkc.extraction.legend import Legend, fold
from mkc.extraction.text import fields_of, page_lines
from mkc.reference.lbs import LbsStructure, fits, is_valid_code

SUBSCRIPT = 0.8
"""A word in at most this share of its neighbour's type size is a subscript of it."""
SUBSCRIPT_GAP = 2.0
"""Points between the end of a word and its subscript."""
_ALNUM = "0-9A-Za-zÄÖÜäöüß"
_DIRECTION = {"Bezug": "Verbrauch", "sVE": "Verbrauch", "Einspeisung": "Erzeugung",
              "Erzeugung": "Erzeugung", "Zweirichtung": "Verbrauch & Erzeugung"}  # fmt: skip
"""A meter's direction in the Codeliste's words, by its purpose; else by its directions."""


@dataclass(frozen=True)
class Region:
    """What the item's region prints: its text lines (with subscripted labels joined, e.g.
    SachsenNetze's `Z` over `1` as `Z1`) and the codes of its `LBS` bullets."""

    lines: tuple[str, ...]
    stated: tuple[str, ...]


def finding(code: str, message: str, **fields: Any) -> dict[str, Any]:
    return {"code": code, **fields, "message": message}


# --- the region -----------------------------------------------------------------------------


def read_region(pdf: bytes, task: dict[str, Any]) -> Region:
    """The item's region (its task's page and bbox); an empty region without a page."""
    page = task.get("page")
    if not isinstance(page, int):
        return Region((), ())
    raw = task.get("bbox")
    bbox = tuple(float(v) for v in raw) if isinstance(raw, list) and len(raw) == 4 else None
    lines = page_lines(pdf, page, bbox)  # type: ignore[arg-type]
    stated = tuple(s.code for s in fields_of(lines).stated_lbs)
    texts = [ln.text for ln in lines] + _subscripted(pdf, page, bbox)  # type: ignore[arg-type]
    return Region(tuple(texts), stated)


def _subscripted(
    pdf: bytes, page: int, bbox: tuple[float, float, float, float] | None
) -> list[str]:
    """Each word followed by its subscript as one word (`Z` and a smaller `1` just after it
    and lower: `Z1`)."""
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        view = document.pages[page - 1]
        if bbox is not None:
            x0, top, x1, bottom = bbox
            box = (max(0.0, x0), max(0.0, top), min(float(view.width), x1),
                   min(float(view.height), bottom))  # fmt: skip
            view = view.crop(box)
        words = view.extract_words(extra_attrs=["size"])
    joined = []
    for base in words:
        for sub in words:
            if (
                float(sub["size"]) <= SUBSCRIPT * float(base["size"])
                and -0.5 <= float(sub["x0"]) - float(base["x1"]) <= SUBSCRIPT_GAP
                and 0 < float(sub["top"]) - float(base["top"]) < float(base["size"])
            ):
                joined.append(f"{base['text']}{sub['text']}")
    return joined


def _pattern(label: str, numbered: bool = False) -> re.Pattern[str]:
    """`label` as printed: spaces allowed between its characters (`Z 1`), not inside another
    word; with `numbered`, also with a number after it (`G1`)."""
    body = r"\s*".join(re.escape(ch) for ch in label)
    suffix = r"(?:\s*\d+)?" if numbered else ""
    return re.compile(f"(?<![{_ALNUM}]){body}{suffix}(?![{_ALNUM}])", re.IGNORECASE)


def _printed(label: str, region: Region, numbered: bool = False) -> bool:
    pattern = _pattern(label, numbered)
    return any(pattern.search(line) for line in region.lines)


# --- the rules ------------------------------------------------------------------------------


def schema_errors(body: dict[str, Any]) -> tuple[MesskonzeptDraft | None, list[dict[str, Any]]]:
    """Rule (a): the draft, or the schema errors that keep it from being one."""
    try:
        return MesskonzeptDraft.model_validate(body), []
    except ValidationError as error:
        found = [
            finding("schema", e["msg"], field=".".join(str(p) for p in e["loc"]) or "(draft)")
            for e in error.errors()
        ]
        return None, found


def label_errors(draft: MesskonzeptDraft, region: Region, legend: Legend) -> list[dict[str, Any]]:
    """Rule (b). A meter label must be printed in the region. A component has no label, so
    its kind stands for it: backed by a printed legend label of that kind (with a number:
    `G1`), the kind itself, or a word that names it (`Wechselrichter` in a footnote)."""
    found = []
    for label in dict.fromkeys(m.label for m in draft.meters):
        if not _printed(label, region):
            found.append(finding("label_not_in_text", f"{label}: printed nowhere in the"
                                 " concept's region; check the read", label=label))  # fmt: skip
    text = fold(" ".join(region.lines))
    for kind in dict.fromkeys(c.kind for c in draft.components):
        labels = [k for k, e in legend.entries.items() if e.kind == "device" and e.code == kind]
        backed = any(_printed(label, region, numbered=True) for label in [*labels, kind]) or any(
            word in text for word in KIND_WORDS.get(kind, ())
        )
        if not backed:
            found.append(finding("label_not_in_text", f"{kind}: the region neither prints its"
                                 " label nor names it; check the read", kind=kind))  # fmt: skip
    return found


def lbs_errors(
    draft: MesskonzeptDraft, printed: set[str], structures: dict[str, LbsStructure]
) -> list[dict[str, Any]]:
    """Rule (c), for the `stated` codes."""
    found = []
    for code in dict.fromkeys(entry.code for entry in draft.lbs if entry.provenance == "stated"):
        if not is_valid_code(code) or code not in structures:
            why = "fails the check digit" if not is_valid_code(code) else "is in no structure"
            found.append(finding("lbs_invalid", f"{code} {why} of the Codeliste", lbs=code))
        if code not in printed:
            why = "is printed neither in the concept's LBS bullets nor in its LBS table row"
            found.append(finding("lbs_not_printed", f"{code} {why}", lbs=code))
    return found


def wiring(draft: MesskonzeptDraft) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Rule (e): the errors and warnings of the tree of `upstream` links."""
    labels = {m.label for m in draft.meters}
    errors = [
        finding("dangling_upstream", f"{m.label}: upstream {m.upstream} is no meter of the draft",
                label=m.label, upstream=m.upstream)
        for m in draft.meters if m.upstream is not None and m.upstream not in labels
    ]  # fmt: skip
    errors += [
        finding("dangling_attached_to", f"{c.kind}: attached_to {c.attached_to} is no meter of"
                " the draft", kind=c.kind, attached_to=c.attached_to)
        for c in draft.components if c.attached_to not in labels
    ]  # fmt: skip
    roots = [m.label for m in draft.meters if m.upstream is None]
    warnings = []
    if not roots:
        errors.append(finding("root_count", "no meter is at the grid connection (upstream null)",
                              roots=[]))  # fmt: skip
    elif len(roots) > 1:
        warnings.append(finding("root_count", f"{len(roots)} meters at the grid connection;"
                                " check the read", roots=roots))  # fmt: skip
    if roots and not errors:
        errors += [
            finding("upstream_cycle", f"{label}: its upstream links never reach the grid",
                    label=label)
            for label, level in levels(draft.meters).items() if level is None
        ]  # fmt: skip
    return errors, warnings


def levels(meters: Sequence[Meter]) -> dict[str, int | None]:
    """Each meter's level: 1 at the grid connection, its upstream's plus one below; None
    when its upstream links never reach the grid."""
    parent: dict[str, str | None] = {}
    for m in meters:
        parent.setdefault(m.label, m.upstream)
    out: dict[str, int | None] = {}
    for label in parent:
        seen, node, depth = set(), label, 1
        while (up := parent.get(node)) is not None and node not in seen:
            seen.add(node)
            node, depth = up, depth + 1
        out[label] = depth if parent.get(node) is None and node not in seen else None
    return out


def direction(meter: Meter) -> str:
    known = _DIRECTION.get(meter.purpose)
    if known is not None:
        return known
    both = set(meter.directions) == {"Bezug", "Einspeisung"}
    return "Verbrauch & Erzeugung" if both else _DIRECTION[meter.directions[0]]


def fitting(draft: MesskonzeptDraft, structure: LbsStructure) -> bool:
    """Whether the draft's topology fits the structure (`mkc.reference.lbs.fits`)."""
    level = levels(draft.meters)
    meters = [(level[m.label] or 0, direction(m)) for m in draft.meters]
    kinds = {c.kind for c in draft.components}
    return fits(meters, structure, generation="G" in kinds, storage="B" in kinds)


def topology_warnings(
    draft: MesskonzeptDraft, structures: dict[str, LbsStructure]
) -> list[dict[str, Any]]:
    """Rule (d), for the stated codes of the Codeliste."""
    stated = dict.fromkeys(e.code for e in draft.lbs if e.provenance == "stated")
    return [
        finding("topology_lbs_mismatch", f"the meters do not fit {code}"
                f" ({structures[code].bezeichnung}); check the read or the code", lbs=code)
        for code in stated if code in structures and not fitting(draft, structures[code])
    ]  # fmt: skip


def summenzaehler_warnings(draft: MesskonzeptDraft, region: Region) -> list[dict[str, Any]]:
    """The region names a Summenzähler and no meter has that purpose (MKC-26 finding)."""
    named = "summenzaehler" in fold(" ".join(region.lines))
    if named and not any(m.purpose == "Summenzähler" for m in draft.meters):
        return [finding("summenzaehler_missing", "the region names a Summenzähler; no meter"
                        " of the draft has that purpose")]  # fmt: skip
    return []
