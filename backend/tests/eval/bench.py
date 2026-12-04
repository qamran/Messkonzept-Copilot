"""Helpers for the MKC-31 tests (eval runner, E1, E2, E9): hand-made gold and drafts.

Pinned interface (assumptions in `handoff/lane-a.md`, section "Red tests (MKC-31)"). The
modules are imported lazily, inside each test, so every test fails on its own missing
name and not as one collection error.

`mkc.eval.metrics` (field-level metrics, design 11.4; the scoring note of decision 102 (20)):

- `score_concept(gold, predicted) -> ConceptScore`; `gold` a `MesskonzeptDraft`-shaped
  dict, `predicted` one or `None` (no draft: a miss, coordinator ruling 2).
  `ConceptScore.fields[name]` has `tp`, `fp`, `fn`, `precision`, `recall`;
  `ConceptScore.exact` is True when every scored field has `fp == fn == 0`.
- Scored fields (at least): `title`, `applications`, `meters` (labels), `upstream`
  (label -> upstream label), `components` (kind on the meter it hangs on), `lbs` (codes
  only), `footnotes`. Not scored: `operator`, `number`, `source`, an LBS entry's
  `rationale` (they differ between gold and extractor by construction).
- Text, labels and codes are compared with whitespace ignored (line breaks included,
  decision 102 (18)); lists are compared as sets of facts, in any order.
- `precision` is `tp / (tp + fp)`, `None` when nothing was predicted; `recall` is
  `tp / (tp + fn)`, `None` when the gold has no fact in that field.
- `aggregate(scores) -> Summary`: `fields[name]` micro-averaged over every score (the sums
  of `tp`, `fp`, `fn`), `exact_match` (exact scores / all scores) and `count`.
- `top_k(ranked, truth, k) -> bool` (any truth code among the first `k`) and
  `top_k_accuracy(pairs, k) -> float` over `(ranked, truth)` pairs.

`mkc.eval.e1`:

- `score_e1(gold, drafts) -> E1Result`: `gold` key -> payload (the keys of the report),
  `drafts` key -> body (keys outside `gold` ignored). `set_sizes == {"gold": n, "drafted":
  m}`; `cases` one per gold key with `key`, `drafted`, `passed` (exact match);
  `summary` the `aggregate` of every gold key, a key without a draft scored as a miss.
- `naive_lbs(pdf, operator_id) -> dict[str, set[str]]`: the MKC-22 baseline
  (`mkc.extraction.naive.naive_tables(pdf, "lbs")`), concept key -> the codes its LBS
  table rows pair with it.
- `score_lbs(gold, found) -> FieldScore`: the baseline's `lbs` field against the gold's
  stated codes, over the gold keys only.

`mkc.eval.e2`:

- `mask_printed_codes(payload) -> dict`: the payload with its `lbs` list emptied and every
  13-digit code (also printed with spaces, `9992 00000 013 3`) removed from its text.
- `e2_cases(gold) -> list[E2Case]`: one per gold key with at least one `stated` code;
  `E2Case.key`, `.draft` (masked), `.truth` (the stated codes).
- `run_e2(cases, infer) -> E2Result`: `infer(MesskonzeptDraft) -> ranked codes`;
  `E2Result.top1`, `.top2`, `.cases` (`key`, `ranked`, `passed` = a top-1 hit).
- `model_infer(client) -> infer`: candidates from code (`mkc.extraction.validate.fitting`),
  rationales from `mkc.extraction.infer.infer_lbs` (role `infer_lbs`).

`mkc.eval.e9.trajectory(turns, *, expected_tools) -> Trajectory` over stored `turn` rows
(`assistant`, `tool_results`, `cost_eur`): `completed`, `steps`, `cost_eur`,
`tool_choice_accuracy`, `valid_args_rate`, `refused`.

`mkc.eval.report`: `write_report(report, out_dir, *, now) -> (json_path, md_path)` named
`<ddMMyyyyHHmmss>-<suite>.json` and `.md`; `regressions(previous, current) -> list[str]`.

CLI: `mkc eval run --suite e1|e2 --split test [--run ID] [--out DIR]` and
`mkc eval diff PREVIOUS CURRENT` (exit 1 when a case regressed, else 0).
"""

import importlib
from types import ModuleType
from typing import Any

BERLIN = "stromnetz-berlin"
DOC = "4e12c90f" + "0" * 56  # a document hash; the real Berlin PDF is never in the repo

GENERATION = "9992000000133"  # Erzeugung mit getrennt gemessener Erzeugung
PLANT_GROUP = "9992000000084"  # printed beside 133 on some Berlin concepts
NO_GENERATION_METER = "9992000000042"
CASCADE_A = "9992000000175"
CASCADE_B = "9992000000183"


def module(name: str) -> ModuleType:
    """`mkc.eval.<name>`, imported when a test needs it."""
    return importlib.import_module(f"mkc.eval.{name}")


def key(number: str, operator: str = BERLIN) -> str:
    return f"{operator}:{number}"


def meter(label: str, purpose: str, directions: list[str], upstream: str | None) -> dict[str, Any]:
    return {
        "label": label,
        "purpose": purpose,
        "directions": directions,
        "upstream": upstream,
        "types": [],
    }


Z1 = meter("Z1", "Zweirichtung", ["Bezug", "Einspeisung"], None)
Z2 = meter("Z2", "Erzeugung", ["Einspeisung"], "Z1")
WR_ON_Z2 = {"kind": "WR", "attached_to": "Z2"}
G_ON_Z2 = {"kind": "G", "attached_to": "Z2"}

FOOTNOTE_1 = (
    "*1) Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei: \n"
    "- Anlagenzusammenfassungen nach KWKG \n"
    "- Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen"
)
FOOTNOTE_2 = "*2) Der Anschluss von Speichern ist auch im Verbrauchspfad möglich"


def stated(code: str, condition: str | None = None, rationale: str = "printed") -> dict[str, Any]:
    return {"code": code, "condition": condition, "provenance": "stated", "rationale": rationale}


def concept(
    number: str,
    *,
    title: str = "Überschusseinspeisung mit Erzeugungsmessung",
    applications: list[str] | None = None,
    meters: list[dict[str, Any]] | None = None,
    components: list[dict[str, Any]] | None = None,
    lbs: list[dict[str, Any]] | None = None,
    footnotes: list[str] | None = None,
    operator: str = "Stromnetz Berlin",
    document: str = DOC,
) -> dict[str, Any]:
    """A `MesskonzeptDraft`-shaped gold payload: Z1 at the grid connection, Z2 the
    generation meter under it, G and WR on Z2, code 133 stated, two footnotes."""
    return {
        "operator": operator,
        "number": number,
        "title": title,
        "applications": ["PV-Anlage", "KWK-Anlage"] if applications is None else applications,
        "meters": [dict(Z1), dict(Z2)] if meters is None else meters,
        "components": [dict(WR_ON_Z2), dict(G_ON_Z2)] if components is None else components,
        "formulas": [],
        "lbs": [stated(GENERATION)] if lbs is None else lbs,
        "footnotes": [FOOTNOTE_1, FOOTNOTE_2] if footnotes is None else footnotes,
        "source": {"document": document, "page": 20},
    }


def as_extracted(payload: dict[str, Any]) -> dict[str, Any]:
    """The same facts as the extractor writes them: its own operator id, the operator id as
    `source.document` and its own rationale (run 2's drafts look like this)."""
    body = {**payload, "operator": BERLIN, "source": {"document": BERLIN, "page": 20}}
    body["lbs"] = [{**e, "rationale": "stated in document"} for e in payload["lbs"]]
    return body
