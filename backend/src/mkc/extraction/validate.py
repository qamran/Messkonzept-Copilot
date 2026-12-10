"""`validate_draft`'s rules (MKC-28, feature 38, design 8.1; decision 93).

Code checks a draft against the item's region text, the document's legend and LBS table, and
the LBS structures of the Codeliste. No model is involved here; the LBS inference
(`mkc.extraction.infer`) only writes the rationales of the candidates this module computes.

Errors (the draft contradicts the document or itself):

- `schema`: the draft is no `MesskonzeptDraft` (then no other rule runs);
- `label_not_in_text`: a meter label, or a component kind the legend has a label for, that
  the region does not print (the diagram labels are text in the PDF, so a missing one is a
  misread; coordinator Q2);
- `lbs_invalid`: a stated code fails the check digit or is no structure of the Codeliste;
- `lbs_not_printed`: a stated code the region's `LBS` bullets and the LBS table row of the
  item's own concept number (Q3) do not print, spaces ignored;
- `dangling_upstream`, `dangling_attached_to`, `upstream_cycle`, and `root_count` for a
  topology without a meter at the grid connection;
- `inferred_not_candidate`: an `inferred` code that is none of the candidates;
- `meter_label_repeated`: two meters that differ share one label (MKC-655, decision 309; the
  review form refuses it, and an exact repeat is already dropped by `MesskonzeptDraft`).

Warnings (a review flag): `root_count` for two or more meters at the grid connection (Q4);
`topology_lbs_mismatch`: the topology fits none of the stated codes' object compositions;
`component_unnamed`: a component kind the legend has no label for and no word names;
`summenzaehler_missing`: the region names a Summenzähler and no meter has that purpose;
`band_not_printed`: a meter type's band that none of the concept's meter-tech rows print
(MKC-655, decision 307; only when the concept has such rows: other operators print kW and A
bands in tables `extract_tables` does not read, so a warning, never an error).
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import product
from typing import Any

from pydantic import ValidationError

from mkc.extraction.diagram import KIND_WORDS
from mkc.extraction.draft import MesskonzeptDraft, Meter
from mkc.extraction.legend import Legend, fold
from mkc.extraction.text import TextFields, kept_read, on_page, page_lines, read_page
from mkc.reference.lbs import LbsStructure, fits, is_valid_code

SUBSCRIPT = 0.8
"""A word in at most this share of its neighbour's type size is a subscript of it."""
SUBSCRIPT_GAP = 2.0
"""Points between the end of a word and its subscript."""
SHORT = 3
"""Characters of a word that may be part of a label printed in pieces (`Z`, `2`, `b`)."""
_ALNUM = "0-9A-Za-zÄÖÜäöüß"
_DIRECTION = {"Bezug": "Verbrauch", "sVE": "Verbrauch", "Einspeisung": "Erzeugung",
              "Erzeugung": "Erzeugung", "Zweirichtung": "Verbrauch & Erzeugung"}  # fmt: skip
"""A meter's direction in the Codeliste's words, by its purpose; else by its directions."""
ANY_DIRECTION = ("Verbrauch", "Erzeugung", "Verbrauch & Erzeugung")

Reader = Callable[..., TextFields]
"""A page's text reader, `(pdf, page, bbox) -> TextFields` (`read_page` or an operator's)."""


@dataclass(frozen=True)
class Region:
    """What the item's region prints: its text lines (with subscripted labels joined, e.g.
    SachsenNetze's `Z` over `1` as `Z1`) and the codes of its `LBS` bullets."""

    lines: tuple[str, ...]
    stated: tuple[str, ...]


def finding(code: str, message: str, **fields: Any) -> dict[str, Any]:
    return {"code": code, **fields, "message": message}


# --- the region -----------------------------------------------------------------------------


def read_region(pdf: bytes, task: dict[str, Any], reader: Reader = read_page) -> Region:
    """The item's region (its task's page and bbox); an empty region without a page. The
    stated codes are `reader`'s, the operator's own text reader (MKC-535, decision 261); the
    lines are the page's, so the diagram's labels stay in them."""
    page = task.get("page")
    if not isinstance(page, int):
        return Region((), ())
    raw = task.get("bbox")
    bbox = tuple(float(v) for v in raw) if isinstance(raw, list) and len(raw) == 4 else None
    lines = page_lines(pdf, page, bbox)  # type: ignore[arg-type]
    stated = tuple(s.code for s in reader(pdf, page, bbox).stated_lbs)
    texts = [ln.text for ln in lines] + join_words(_words(pdf, page, bbox))  # type: ignore[arg-type]
    return Region(tuple(texts), stated)


def _words(
    pdf: bytes, page: int, bbox: tuple[float, float, float, float] | None
) -> list[dict[str, Any]]:
    def read(view: Any) -> list[dict[str, Any]]:
        if bbox is not None:
            x0, top, x1, bottom = bbox
            box = (max(0.0, x0), max(0.0, top), min(float(view.width), x1),
                   min(float(view.height), bottom))  # fmt: skip
            view = view.crop(box)
        return list(view.extract_words(extra_attrs=["size"]))

    # MKC-617: the kept document of `page_lines` (one parse per page, not one per draft), and
    # the words of a crop kept; each call gets its own copies of the word dicts.
    kept = kept_read(pdf, ("words", page, bbox), lambda: on_page(pdf, page, read))
    return [dict(word) for word in kept]


def join_words(words: Sequence[dict[str, Any]]) -> list[str]:
    """Short words printed as one label, each joined as one more word of the region: a word
    and its subscript (smaller, right after it and lower: SachsenNetze's `Z` over `1`), and
    short words of one size on one baseline less than half that size apart (Berlin p. 19
    prints `Z`, `2`, `b` skewed, so pdfplumber reads them as lines of their own)."""
    joined = []
    for base in words:
        size, top = float(base["size"]), float(base["top"])
        for sub in words:
            gap = float(sub["x0"]) - float(base["x1"])
            if (
                float(sub["size"]) <= SUBSCRIPT * size
                and -1.0 <= gap <= SUBSCRIPT_GAP
                and 0 < float(sub["top"]) - top < size
            ):
                joined.append(f"{base['text']}{sub['text']}")
        chain = [base]
        while len(chain) < 4 and (nxt := _next_short(words, chain[-1])) is not None:
            chain.append(nxt)
        if len(chain) > 1:
            joined.append("".join(str(w["text"]) for w in chain))
    return joined


def _next_short(words: Sequence[dict[str, Any]], word: dict[str, Any]) -> dict[str, Any] | None:
    """The short word right after `word` on its baseline, in its size, if both are short."""
    size = float(word["size"])
    if len(str(word["text"])) > SHORT:
        return None
    for other in words:
        if (
            len(str(other["text"])) <= SHORT
            and abs(float(other["top"]) - float(word["top"])) < 1.0
            and abs(float(other["size"]) - size) < 0.5
            and -0.5 <= float(other["x0"]) - float(word["x1"]) <= size / 2
        ):
            return other
    return None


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


def label_findings(
    draft: MesskonzeptDraft, region: Region, legend: Legend
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Rule (b): its errors and warnings. A meter label must be printed in the region. A
    component has no label, so its kind stands for it: backed by a printed legend label of
    that kind (with a number: `G1`), the kind itself, or a word that names it (`Wechselrichter`
    in a footnote). A kind the legend has a label for is an error when not backed; a kind it
    has none for (Berlin's unlabelled inverter, whose footnote some pages leave out) can't be
    checked against a label, so it is only the warning `component_unnamed`."""
    errors, warnings = [], []
    for label in dict.fromkeys(m.label for m in draft.meters):
        if not _printed(label, region):
            errors.append(finding("label_not_in_text", f"{label}: printed nowhere in the"
                                  " concept's region; check the read", label=label))  # fmt: skip
    text = fold(" ".join(region.lines))
    for kind in dict.fromkeys(c.kind for c in draft.components):
        labels = [k for k, e in legend.entries.items() if e.kind == "device" and e.code == kind]
        backed = any(_printed(label, region, numbered=True) for label in [*labels, kind]) or any(
            word in text for word in KIND_WORDS.get(kind, ())
        )
        if backed:
            continue
        if labels:
            errors.append(finding("label_not_in_text", f"{kind}: the region neither prints its"
                                  " label nor names it; check the read", kind=kind))  # fmt: skip
        else:
            warnings.append(finding("component_unnamed", f"{kind}: no label of the legend and no"
                                    " word of the region names it; check the read",
                                    kind=kind))  # fmt: skip
    return errors, warnings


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
    """Whether the draft's topology fits the structure (`mkc.reference.lbs.fits`). An
    Abgrenzung meter may take any direction: in a cascade it is the Differenzmessung, whose
    direction in the Codeliste a drawing does not show."""
    level = levels(draft.meters)
    options = [ANY_DIRECTION if m.purpose == "Abgrenzung" else (direction(m),)
               for m in draft.meters]  # fmt: skip
    kinds = {c.kind for c in draft.components}
    return any(
        fits([(level[m.label] or 0, d) for m, d in zip(draft.meters, chosen, strict=True)],
             structure, generation="G" in kinds, storage="B" in kinds)
        for chosen in product(*options)
    )  # fmt: skip


def bundles(draft: MesskonzeptDraft) -> list[MesskonzeptDraft]:
    """One part per meter at the grid connection: its meters and their components."""
    parent = {m.label: m.upstream for m in draft.meters}
    parts = []
    for root in (m.label for m in draft.meters if m.upstream is None):

        def under(label: str | None, root: str = root) -> bool:
            seen = set()
            while label is not None and label not in seen:
                if label == root:
                    return True
                seen.add(label)
                label = parent.get(label)
            return False

        meters = [m for m in draft.meters if under(m.label)]
        components = [c for c in draft.components if under(c.attached_to)]
        parts.append(draft.model_copy(update={"meters": meters, "components": components}))
    return parts


def topology_warnings(
    draft: MesskonzeptDraft, structures: dict[str, LbsStructure]
) -> list[dict[str, Any]]:
    """Rule (d), for the stated codes of the Codeliste. Operators print alternatives for one
    drawing (Berlin: `mit` and `ohne gemessene Erzeugung`), so it warns only when the topology
    fits none of them. Two meters at the grid connection may be two bundles (Berlin 11: the
    household and the heat pump, each `...026`): then each one's part may fit on its own."""
    stated = [c for c in dict.fromkeys(e.code for e in draft.lbs if e.provenance == "stated")
              if c in structures]  # fmt: skip

    def fits_one(part: MesskonzeptDraft) -> bool:
        return any(fitting(part, structures[code]) for code in stated)

    parts = bundles(draft)
    if not stated or fits_one(draft) or (len(parts) > 1 and all(map(fits_one, parts))):
        return []
    names = "; ".join(f"{code} ({structures[code].bezeichnung})" for code in stated)
    return [finding("topology_lbs_mismatch", f"the meters fit none of the stated codes: {names};"
                    " check the read or the codes", lbs=stated)]  # fmt: skip


def summenzaehler_warnings(draft: MesskonzeptDraft, region: Region) -> list[dict[str, Any]]:
    """The region names a Summenzähler and no meter has that purpose (MKC-26 finding)."""
    named = "summenzaehler" in fold(" ".join(region.lines))
    if named and not any(m.purpose == "Summenzähler" for m in draft.meters):
        return [finding("summenzaehler_missing", "the region names a Summenzähler; no meter"
                        " of the draft has that purpose")]  # fmt: skip
    return []


def repeated_label_errors(draft: MesskonzeptDraft) -> list[dict[str, Any]]:
    """MKC-655 (decision 309): one `meter_label_repeated` error per label that two meters
    share. `MesskonzeptDraft` already dropped exact repeats, so these meters differ; the
    review form refuses two meters with one label."""
    counts: dict[str, int] = {}
    for m in draft.meters:
        counts[m.label] = counts.get(m.label, 0) + 1
    return [
        finding("meter_label_repeated", f"{label}: {n} meters that differ share this label;"
                " give each meter its printed label or keep one", label=label)
        for label, n in counts.items() if n > 1
    ]  # fmt: skip


def _bare(text: str) -> str:
    return re.sub(r"\s", "", text)


def band_warnings(draft: MesskonzeptDraft, printed: set[str]) -> list[dict[str, Any]]:
    """MKC-655 (decision 307): one `band_not_printed` warning per distinct meter-type band
    that is none of `printed` (the bands of the concept's meter-tech rows), whitespace
    ignored. With `printed` empty nothing can be judged, so nothing is flagged."""
    known = {_bare(b) for b in printed}
    if not known:
        return []
    bands = dict.fromkeys(t.band for m in draft.meters for t in m.types)
    return [
        finding("band_not_printed", f"{band}: the concept's meter table prints no such power"
                " band; copy the band as printed", band=band)
        for band in bands if _bare(band) not in known
    ]  # fmt: skip
