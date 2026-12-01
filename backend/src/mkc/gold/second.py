"""A second gold drafter's reading of a drafted item (MKC-30.12, decision 102 (11)).

The review page's Gold check shows where another drafter read a field differently, as hints
next to the field; the drafted payload stays what the user edits and saves.

- `load_second_opinions` stores, per key of an `mkc gold export` document, the file's payload
  and drafter as the drafted row's second opinion (`second_payload`, `second_drafted_by`) when
  that drafter differs from the row's own. Blind items and same-drafter items are skipped.
  Every item is checked first (a `MesskonzeptDraft`, facts only, a drafted row exists, a
  drafter named) and nothing is stored when one fails. Loading again stores the same values;
  a new file replaces them. The drafted payload, `drafted_by`, `verified_by` and blind rows
  are never touched.
- `differences(drafted, second)`: the fields where the second opinion differs, each with the
  second opinion's value. Meters are matched by label (spaces ignored); applications,
  components, formulas and LBS codes are compared as sorted sets. Marked footnotes (`*1)`)
  are matched by their marker (`footnotes[*1)]`), unmarked notes compared as a set, both
  with whitespace collapsed (the user's footnote rule, MKC-30.14).
"""

import json
import re
from dataclasses import dataclass
from typing import Any, cast

from pydantic import ValidationError
from sqlalchemy.orm import Session

from mkc.db.models import GoldItem
from mkc.extraction.draft import MesskonzeptDraft
from mkc.gold.exchange import GoldFileError, drafted_item
from mkc.gold.facts import facts_only_problems

METER_FIELDS = ("purpose", "directions", "upstream", "types")


@dataclass(frozen=True)
class SecondOpinionResult:
    stored: int
    skipped: int  # blind items and items by the drafted row's own drafter


def load_second_opinions(session: Session, document: Any) -> SecondOpinionResult:
    """Store the second opinions of `document`, all or nothing (see the module doc)."""
    items = document.get("items") if isinstance(document, dict) else None
    if not isinstance(items, list):
        raise GoldFileError(['the file needs {"items": [...]}'])
    problems: list[str] = []
    planned: list[tuple[GoldItem, dict[str, Any], str]] = []
    skipped = 0
    for index, item in enumerate(items):
        if not isinstance(item, dict) or not isinstance(item.get("key"), str):
            problems.append(f"item {index}: needs a key")
            continue
        key = item["key"]
        if item.get("blind") is True:
            skipped += 1
            continue
        drafter, payload = item.get("drafted_by"), item.get("payload")
        if not isinstance(drafter, str) or not drafter.strip():
            problems.append(f"{key}: names no drafter (drafted_by)")
            continue
        try:
            MesskonzeptDraft.model_validate(payload)
        except ValidationError as error:
            problems.append(f"{key}: not a MesskonzeptDraft: {error.error_count()} errors")
            continue
        problems += [f"{key}: {p}" for p in facts_only_problems(payload)]
        row = drafted_item(session, key, lock=True)
        if row is None:
            problems.append(f"{key}: no drafted item")
            continue
        if row.drafted_by == drafter:
            skipped += 1
            continue
        planned.append((row, cast(dict[str, Any], payload), drafter))
    if problems:
        raise GoldFileError(problems)
    for row, payload, drafter in planned:
        row.second_payload = payload
        row.second_drafted_by = drafter
    return SecondOpinionResult(stored=len(planned), skipped=skipped)


def _label(value: Any) -> str:
    return "".join(str(value or "").split())


def _spaced(value: Any) -> Any:
    """`value` with every string's whitespace collapsed: line breaks and runs of spaces are no
    difference (MKC-30.19: long text keeps the user's line breaks)."""
    if isinstance(value, str):
        return " ".join(value.split())
    if isinstance(value, list):
        return [_spaced(v) for v in value]
    if isinstance(value, dict):
        return {k: _spaced(v) for k, v in value.items()}
    return value


def _canonical(value: Any) -> str:
    return json.dumps(_spaced(value), sort_keys=True, ensure_ascii=False)


def _as_set(values: Any) -> list[Any]:
    """`values` as a sorted list without duplicates (a set of JSON values), whitespace
    collapsed."""
    items = values if isinstance(values, list) else []
    unique = {_canonical(v): _spaced(v) for v in items}
    return [unique[k] for k in sorted(unique)]


def _meters(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    meters = payload.get("meters")
    found: dict[str, dict[str, Any]] = {}
    for meter in meters if isinstance(meters, list) else []:
        if isinstance(meter, dict):
            found.setdefault(_label(meter.get("label")), meter)
    return found


def _meter_value(meter: dict[str, Any], field: str) -> Any:
    value = meter.get(field)
    if field == "directions":
        return sorted(value) if isinstance(value, list) else []
    if field == "upstream":
        return _label(value) or None
    if field == "types":
        return _as_set(value)
    return value


def _components(payload: dict[str, Any]) -> list[Any]:
    parts = payload.get("components")
    return _as_set([
        {"kind": c.get("kind"), "attached_to": _label(c.get("attached_to"))}
        for c in (parts if isinstance(parts, list) else []) if isinstance(c, dict)
    ])  # fmt: skip


def _codes(payload: dict[str, Any]) -> list[Any]:
    entries = payload.get("lbs")
    return sorted({
        str(e.get("code")) for e in (entries if isinstance(entries, list) else [])
        if isinstance(e, dict)
    })  # fmt: skip


MARKER = re.compile(r"^\s*(\*\d+\))")
"""A footnote's marker at its start, as printed: `*1)`."""


def _footnotes(values: Any) -> tuple[dict[str, str], dict[str, str]]:
    """Marked footnotes by marker and unmarked notes by text, each whitespace-collapsed,
    mapped to the entry as given."""
    marked: dict[str, str] = {}
    unmarked: dict[str, str] = {}
    for value in values if isinstance(values, list) else []:
        text = " ".join(str(value).split())
        found = MARKER.match(text)
        if found:
            marked.setdefault(found.group(1), str(value))
        else:
            unmarked.setdefault(text, str(value))
    return marked, unmarked


def _footnote_differences(drafted: Any, second: Any) -> list[dict[str, Any]]:
    """`footnotes[*1)]` for a marked footnote that differs or is on one side only (the
    second's entry, None when it lacks it); `footnotes` with the second's unmarked notes
    when those differ."""
    ma, ua = _footnotes(drafted)
    mb, ub = _footnotes(second)
    found: list[dict[str, Any]] = []
    for marker in sorted({*ma, *mb}, key=lambda m: int(m[1:-1])):
        a = " ".join(ma[marker].split()) if marker in ma else None
        b = " ".join(mb[marker].split()) if marker in mb else None
        if a != b:
            found.append({"path": f"footnotes[{marker}]", "value": mb.get(marker)})
    if set(ua) != set(ub):
        found.append({"path": "footnotes", "value": list(ub.values())})
    return found


def differences(drafted: Any, second: Any) -> list[dict[str, Any]]:
    """The fields where `second` reads `drafted` differently, with the second value."""
    a = drafted if isinstance(drafted, dict) else {}
    b = second if isinstance(second, dict) else {}
    found: list[dict[str, Any]] = []
    if _spaced(a.get("title")) != _spaced(b.get("title")):
        found.append({"path": "title", "value": b.get("title")})
    if _as_set(a.get("applications")) != _as_set(b.get("applications")):
        found.append({"path": "applications", "value": b.get("applications")})
    ma, mb = _meters(a), _meters(b)
    for label in [*ma, *(k for k in mb if k not in ma)]:
        if label not in mb:
            found.append({"path": f"meters[{label}]", "value": None})
        elif label not in ma:
            found.append({"path": f"meters[{label}]", "value": mb[label]})
        else:
            for field in METER_FIELDS:
                if _meter_value(ma[label], field) != _meter_value(mb[label], field):
                    found.append({"path": f"meters[{label}].{field}",
                                  "value": mb[label].get(field)})  # fmt: skip
    if _components(a) != _components(b):
        found.append({"path": "components", "value": _components(b)})
    if _as_set(a.get("formulas")) != _as_set(b.get("formulas")):
        found.append({"path": "formulas", "value": b.get("formulas")})
    if _codes(a) != _codes(b):
        found.append({"path": "lbs", "value": _codes(b)})
    found += _footnote_differences(a.get("footnotes"), b.get("footnotes"))
    return found
