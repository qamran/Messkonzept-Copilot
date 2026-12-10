"""The eval gate's default suite: E1 over a fixed Berlin test-split subset (MKC-35, ruling H10).

The extraction prompts are what a PR can degrade, so the gate scores extraction (E1); E2's
scores do not depend on the model. The subset is the file `eval/gate/subset.yaml` (keys
only). `e1_evaluate` composes three seams, so it is tested on fakes:

- `gold(keys)`: the verified gold payloads of the keys (the default reads the database).
- `extract(client, operator)`: key -> draft for one operator's catalogue, extracted with the
  gate's client. The default (`mkc.cli`) starts a run for the operator, which fetches the
  PDF at runtime from its allow-listed URL through the existing fetch code, and processes it
  inline (`run_drafts` reads the drafts back).
- the scorer: `mkc.eval.e1.score_e1`, as `mkc eval run --suite e1`.

The report is the gate's shape: flat `metrics` (`exact_match`, and `<field>_precision` and
`<field>_recall` per field; a rate with nothing to count is 1.0) and `cases` (`key`,
`passed`). A key without gold is left out of the report, so a baseline case missing now
counts as a regression (`gate.compare`). `prompt_versions` names the prompt versions the
extraction's calls sent, as every eval report does (MKC-595.14, decision 287): the gate's
`CappedClient` notes them; a client that notes none gives an empty list.
"""

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from mkc.db.models import Draft, Item
from mkc.eval import e1
from mkc.eval.metrics import FIELDS, Summary
from mkc.eval.paths import eval_path
from mkc.gold.split import concept_key, natural_order, operator_of

SUBSET_FILE = eval_path("gate", "subset.yaml")  # MKC-626: MKC_EVAL_DIR
SUITE = "e1-berlin-test"

Gold = Callable[[Sequence[str]], Mapping[str, Mapping[str, Any]]]
Extract = Callable[[Any, str], Mapping[str, Any]]


def load_subset(path: Path = SUBSET_FILE) -> list[str]:
    """The subset's keys, as listed under `keys:`."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [str(k) for k in data.get("keys") or []]


def flat_metrics(summary: Summary) -> dict[str, float]:
    """`exact_match` and each field's precision and recall as plain floats."""
    found = {"exact_match": summary.exact_match if summary.exact_match is not None else 0.0}
    for name in FIELDS:
        score = summary.fields[name]
        for rate in ("precision", "recall"):
            value = getattr(score, rate)
            found[f"{name}_{rate}"] = 1.0 if value is None else float(value)
    return found


def e1_evaluate(keys: Sequence[str], *, gold: Gold, extract: Extract) -> Callable[[Any], Any]:
    """The gate's `evaluate`: extract each operator of `keys` once with the gate's client and
    score the drafts of `keys` against their gold."""

    def evaluate(client: Any) -> dict[str, Any]:
        payloads = gold(keys)
        wanted = [k for k in keys if k in payloads]
        drafts: dict[str, Any] = {}
        for operator in sorted({operator_of(k) for k in keys}):
            found = extract(client, operator)
            drafts.update({k: v for k, v in found.items() if k in payloads})
        result = e1.score_e1({k: payloads[k] for k in wanted}, drafts)
        return {
            "suite": SUITE,
            "metrics": flat_metrics(result.summary),
            "cases": [{"key": c.key, "passed": c.passed} for c in result.cases],
            "prompt_versions": sorted(getattr(client, "prompt_versions", None) or ()),
        }

    return evaluate


def run_drafts(session: Session, run_id: int) -> dict[str, Any]:
    """Key (`<operator>:<concept>`) -> the newest draft body of each item of the run."""
    found: dict[str, Any] = {}
    items = session.scalars(select(Item).where(Item.run_id == run_id).order_by(Item.id))
    for item in items:
        body = session.scalars(
            select(Draft.body).where(Draft.item_id == item.id).order_by(Draft.id.desc())
        ).first()
        if body is not None:
            found[concept_key(str(item.task.get("operator_id")), item.concept_key)] = body
    return {k: found[k] for k in sorted(found, key=natural_order)}
