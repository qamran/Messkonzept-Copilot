"""The suites of `mkc eval run` over the database (MKC-31.5, decisions 105 to 107).

- The gold of a report: kind `concept`, not blind, verified, on the report's side of the
  split file (`split_path()`). An operator with keys on that side but no verified gold gets
  set size 0 and no cases, and the report says so (coordinator ruling 7).
- E1 and E9 read a stored run (`--run`): no model call (coordinator ruling 1). An item's key
  is `<task.operator_id>:<concept_key>`; its draft is the `draft` row of that item. Models
  are the run's `run_log` model names, prompt versions the `prompt_version`s its `run_log`
  model rows carry (the harness system prompt `extract_system`, MKC-595.14) and those of its
  stored tool results (`read_diagram`), `spend_eur` the turn costs of the report's items
  (failed ones included) and `run_spend_eur` those of the whole run (ruling 5).
- E2 takes the gold alone and an `infer` built on a model client by the caller.

Reports hold facts and scores only: keys, counts, codes, rates. No field text.
"""

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from mkc.db.models import Draft, GoldItem, Item, ReviewDecision, Run, RunLog, Turn
from mkc.eval import e1, e2, e9
from mkc.eval.metrics import FIELDS
from mkc.gold.split import Side, concept_key, load_split, natural_order, operator_of, split_path
from mkc.harness.blobs import PREFIX, BlobStore, DbBlobStore
from mkc.harness.checkpoint import stored_result
from mkc.harness.drafts import item_operator, stamp_source
from mkc.harness.limits import run_usage

BASELINE_METHOD = "naive_tables (MKC-22, pdftotext-style lines), lbs field only"


class UnknownRun(LookupError):
    """No run has this id."""


def side_keys(side: Side) -> list[str]:
    """The keys of the split file on `side`, in natural order."""
    split = load_split(split_path())
    return sorted((k for k, s in split.assignments.items() if s == side), key=natural_order)


def verified_gold(session: Session, side: Side) -> dict[str, dict[str, Any]]:
    """Key -> payload of the verified, not blind concept gold on `side`."""
    keys = set(side_keys(side))
    rows = session.scalars(
        select(GoldItem).where(
            GoldItem.kind == "concept",
            GoldItem.blind.is_(False),
            GoldItem.verified_by.is_not(None),
            GoldItem.payload.is_not(None),
        )
    )
    found = {row.key: dict(row.payload or {}) for row in rows if row.key in keys}
    return {k: found[k] for k in sorted(found, key=natural_order)}


def _operators(side: Side, gold: Iterable[str]) -> dict[str, list[str]]:
    """Every operator with a key on `side`, with its gold keys (maybe none)."""
    by_operator: dict[str, list[str]] = {operator_of(k): [] for k in side_keys(side)}
    for k in gold:
        by_operator.setdefault(operator_of(k), []).append(k)
    return dict(sorted(by_operator.items()))


def _no_gold_notes(operators: Mapping[str, list[str]], side: Side) -> list[str]:
    return [
        f"{op}: no verified gold on the {side} side; set size 0, no cases (not an error)."
        for op, keys in operators.items()
        if not keys
    ]


def _money(value: Decimal) -> str:
    return str(Decimal(value).quantize(Decimal("0.000001")))


def _run(session: Session, run_id: int) -> Run:
    run = session.get(Run, run_id)
    if run is None:
        raise UnknownRun(f"no run {run_id}")
    return run


def _items(session: Session, run_id: int, keys: Iterable[str]) -> dict[str, Item]:
    """The run's item per key of `keys` (the latest one when a key has more than one)."""
    wanted = set(keys)
    found: dict[str, Item] = {}
    for item in session.scalars(select(Item).where(Item.run_id == run_id).order_by(Item.id)):
        k = concept_key(str(item.task.get("operator_id")), item.concept_key)
        if k in wanted:
            found[k] = item
    return found


def _turns(session: Session, item_ids: Iterable[int]) -> dict[int, list[Turn]]:
    ids = list(item_ids)
    out: dict[int, list[Turn]] = defaultdict(list)
    if ids:
        rows = session.scalars(
            select(Turn).where(Turn.item_id.in_(ids)).order_by(Turn.item_id, Turn.number)
        )
        for turn in rows:
            out[turn.item_id].append(turn)
    return out


def _resolved(turn: Turn, blobs: BlobStore) -> dict[str, Any]:
    """The turn as `e9.trajectory` reads it, every result inline."""
    results = [
        {**entry, "result": stored_result(entry, blobs)} for entry in turn.tool_results or []
    ]
    return {"assistant": turn.assistant, "tool_results": results, "cost_eur": turn.cost_eur}


def _models(session: Session, run_id: int) -> list[str]:
    names = session.scalars(
        select(RunLog.name).where(RunLog.run_id == run_id, RunLog.kind == "model").distinct()
    )
    return sorted(set(names))


def _prompt_versions(session: Session, run_id: int, turns: Iterable[dict[str, Any]]) -> list[str]:
    """The versions the run's model calls sent (`run_log` detail) and its tool results name."""
    details = session.scalars(
        select(RunLog.detail).where(RunLog.run_id == run_id, RunLog.kind == "model")
    )
    found = {str(d["prompt_version"]) for d in details if d and d.get("prompt_version")}
    for turn in turns:
        for entry in turn["tool_results"]:
            data = (entry.get("result") or {}).get("data")
            if isinstance(data, Mapping) and data.get("prompt_version"):
                found.add(str(data["prompt_version"]))
    return sorted(found)


def _stored_run(
    session: Session, run_id: int, keys: Iterable[str]
) -> tuple[dict[str, Item], dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """The run's items of `keys`, their resolved turns, and the facts every report names."""
    _run(session, run_id)
    items = _items(session, run_id, keys)
    blobs = DbBlobStore(session)
    rows = _turns(session, (i.id for i in items.values()))
    turns = {k: [_resolved(t, blobs) for t in rows.get(i.id, [])] for k, i in items.items()}
    every = [t for ts in turns.values() for t in ts]
    spend = sum((Decimal(str(t["cost_eur"])) for t in every), Decimal(0))
    facts = {
        "run_id": run_id,
        "models": _models(session, run_id),
        "prompt_versions": _prompt_versions(session, run_id, every),
        "spend_eur": _money(spend),
        "run_spend_eur": _money(run_usage(session, run_id).cost_eur),
    }
    return items, turns, facts


EDITED_UNSCORED = "edited by a reviewer; no save_draft call in its turns"


def _edited(session: Session, items: Mapping[str, Item]) -> set[str]:
    """The keys whose item has a stored `edit` decision: its `Draft.body` is the reviewer's."""
    by_id = {item.id: k for k, item in items.items()}
    if not by_id:
        return set()
    rows = session.scalars(
        select(ReviewDecision.item_id).where(
            ReviewDecision.item_id.in_(by_id), ReviewDecision.action == "edit"
        )
    )
    return {by_id[i] for i in rows}


def _saved_draft(
    turns: Iterable[Mapping[str, Any]], document_hash: str | None, operator: str | None = None
) -> dict[str, Any] | None:
    """The draft of the item's last successful `save_draft` call: the extractor's output, with
    the item's `document_hash` as its `source.document` and its `operator` (if known), as
    `save_draft` stores it (decisions 319 and 327)."""
    saved = None
    for turn in turns:
        calls = {c.get("id"): c for c in (turn.get("assistant") or {}).get("tool_calls") or []}
        for entry in turn.get("tool_results") or []:
            call = calls.get(entry.get("tool_call_id"))
            ok = (entry.get("result") or {}).get("ok")
            if entry.get("name") == "save_draft" and ok and call is not None:
                draft = (call.get("args") or {}).get("draft")
                if isinstance(draft, dict):
                    saved = draft
    return stamp_source(saved, document_hash, operator) if saved is not None else None


def e1_report(
    session: Session, run_id: int, side: Side, get_pdf: Callable[[str], bytes]
) -> dict[str, Any]:
    """E1 of a stored run against the verified gold of `side`, with the naive baseline."""
    gold = verified_gold(session, side)
    items, turns, facts = _stored_run(session, run_id, gold)
    edited = _edited(session, items)
    drafts: dict[str, Any] = {}
    excluded = []
    for k, item in items.items():
        body = session.scalars(
            select(Draft.body).where(Draft.item_id == item.id).order_by(Draft.id.desc())
        ).first()
        if k in edited:
            operator = item_operator(session, item.document_hash, item.task)
            body = _saved_draft(turns[k], item.document_hash, operator)
            if body is None:
                excluded.append({"key": k, "reason": EDITED_UNSCORED})
                continue
        if body is not None:
            drafts[k] = body
    left_out = {e["key"] for e in excluded}
    notes = _no_gold_notes(_operators(side, gold), side)
    notes += [f"{e['key']}: left out of the metrics ({e['reason']})." for e in excluded]
    gold = {k: v for k, v in gold.items() if k not in left_out}
    result = e1.score_e1(gold, drafts)
    baseline: dict[str, Any] = {"method": BASELINE_METHOD}
    found: dict[str, set[str]] = {}
    documents = {(i.document_hash, str(i.task.get("operator_id"))) for i in items.values()}
    for digest, operator in sorted(documents):
        try:
            pdf = get_pdf(PREFIX + digest)
        except KeyError:
            notes.append(f"baseline: the PDF of {operator} ({digest[:12]}) is not in the store.")
            continue
        found.update(e1.naive_lbs(pdf, operator))
    baseline["fields"] = {"lbs": e1.score_lbs(gold, found).as_json()}
    operators = {
        op: {"gold": len(keys), "drafted": sum(1 for k in keys if k in drafts)}
        for op, keys in _operators(side, gold).items()
    }
    return {
        "suite": "e1",
        "split": side,
        **facts,
        "set_sizes": {**result.set_sizes, "edited": len(edited)},
        "operators": operators,
        "notes": notes,
        "excluded": excluded,
        "metrics": {
            "exact_match": result.summary.exact_match,
            "count": result.summary.count,
            "fields": {n: result.summary.fields[n].as_json() for n in FIELDS},
        },
        "baseline": baseline,
        "cases": [
            {
                "key": c.key,
                "drafted": c.drafted,
                "passed": c.passed,
                "edited": c.key in edited,
                "misses": {
                    n: {"fp": f.fp, "fn": f.fn}
                    for n, f in c.score.fields.items()
                    if (f.fp or f.fn) and c.drafted
                },
            }
            for c in result.cases
        ],
    }


def e2_report(session: Session, side: Side, infer: e2.ModelInfer) -> dict[str, Any]:
    """E2 on the verified gold of `side`, codes masked; `infer` holds the model client."""
    gold = verified_gold(session, side)
    cases = e2.e2_cases(gold)
    result = e2.run_e2(cases, infer)
    case_keys = {c.key for c in cases}
    operators = {
        op: {"gold": len(keys), "cases": sum(1 for k in keys if k in case_keys)}
        for op, keys in _operators(side, gold).items()
    }
    return {
        "suite": "e2",
        "split": side,
        "models": infer.models,
        "prompt_versions": [infer.prompt_version],
        "spend_eur": _money(infer.spend_eur),
        "set_sizes": {"gold": len(gold), "cases": len(cases)},
        "operators": operators,
        "notes": [
            *_no_gold_notes(_operators(side, gold), side),
            "Input: the gold topology with every printed code masked. Scored as an unranked"
            " candidate set (decision 106); the model call writes rationales only.",
        ],
        "metrics": {
            "top1": result.top1,
            "top2": result.top2,
            "recall": result.recall,
            "mean_set_size": result.mean_set_size,
        },
        "cases": [
            {
                "key": c.key,
                "candidates": c.candidates,
                "truth": c.truth,
                "passed": c.passed,
                "top2": c.top2,
                "found": c.found,
            }
            for c in result.cases
        ],
    }


def e9_report(session: Session, run_id: int, side: Side) -> dict[str, Any]:
    """E9: the trajectory of every item of a stored run whose key is on `side`."""
    items, turns, facts = _stored_run(session, run_id, side_keys(side))
    keys = sorted(items, key=natural_order)
    paths = {k: e9.trajectory(turns[k]) for k in keys}
    calls = sum(t.calls for t in paths.values())
    chosen = sum(t.chosen_well for t in paths.values())
    valid = sum(t.valid_calls for t in paths.values())
    n = len(paths)
    completed = sum(1 for t in paths.values() if t.completed)
    return {
        "suite": "e9",
        "split": side,
        **facts,
        "set_sizes": {"items": n, "completed": completed},
        "notes": [],
        "metrics": {
            "completion_rate": completed / n if n else None,
            "mean_steps": sum(t.steps for t in paths.values()) / n if n else None,
            "mean_cost_eur": float(sum(t.cost_eur for t in paths.values()) / n) if n else None,
            "tool_choice_accuracy": chosen / calls if calls else None,
            "valid_args_rate": valid / calls if calls else None,
            "refused": sum(t.refused for t in paths.values()),
        },
        "cases": [
            {
                "key": k,
                "passed": t.completed,
                "steps": t.steps,
                "calls": t.calls,
                "refused": t.refused,
                "cost_eur": _money(t.cost_eur),
                "failure": items[k].failure_reason,
            }
            for k, t in paths.items()
        ],
    }
