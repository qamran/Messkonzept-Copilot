"""E6, model comparison (MKC-34, feature 49, design 11.4, decisions 216 to 218).

`run_e6` runs a fixed E1/E2 subset once per candidate model and role, and reports accuracy,
cost and latency per model and role. The candidates and the subset are kept in the repo
(`eval/e6/candidates.yaml`). The choice of a model per role is MKC-365's, not this runner's.

- **Roles:** `extract_vision` (the extraction arm, scored by E1) and `infer_lbs` (E2's
  `model_infer`, scored by E2). These are the roles the MKC-31 metrics score.
- **Override:** a candidate replaces its role's model in a copy of the base config for its
  own pass only; `models.yaml` and the base config are never changed. A candidate's price in
  the file is used for that model; without one, `models.yaml` must price it. An unpriced
  candidate is refused before any model is built.
- **Cost and latency** come from the model client's call traces: `cost_eur` is the sum of
  every call of the candidate's pass (an extraction pass may also call other roles, such as
  `validate_draft`'s `infer_lbs`, on the base config's model), `latency_ms` the mean per
  call (0 on replay: no call is made).
- **Cap (`max_eur`):** before each call, the spend so far plus an upper bound of that call
  must stay within the cap, or the call is not made and no candidate starts after it. The
  bound: the request's input tokens at the input price (its text by its size in bytes, as a
  token is at least one byte; each image by its pixels, ceil(width x height / 750), or by its
  bytes when its header can't be read), plus
  the largest output of a call so far for that candidate and role at the output price, and
  never less than that candidate and role's dearest call so far. A call in flight holds its
  bound until it returns (a call the harness abandoned at the turn deadline included), and a
  call that fails without usage is charged its bound, as the provider may have billed it
  (rulings A18, A19). A first call's output is not known in advance: no provider call sets
  an output-token limit (decision 217).
- **Errors:** a replay miss marks that candidate `replay_miss` and the run goes on; a setup
  error (`ModelConfigError`, a refused key among them) ends the run; any other error of a
  model call marks that candidate `model_error` and the run goes on: no accuracy, even when
  the arm swallowed the error and still scored (a lower score from failed calls is no fair
  comparison; ruling A16), and the note gives the number of failed calls and the last error's
  class only. The guard sees each error even when the extraction arm swallows it, as the
  harness does. An extraction run that did not settle (a run limit, `model_unavailable`,
  items left queued or running) marks the candidate `run_stopped`, its note giving the stop
  reason (ruling A17).
"""

import json
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, cast

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Draft, Item, Run
from mkc.eval import e1, e2
from mkc.eval.metrics import compare
from mkc.eval.paths import eval_path
from mkc.extraction import infer
from mkc.gold.split import concept_key
from mkc.harness.start import ItemSpec
from mkc.harness.states import ItemState, RunState
from mkc.models.client import CallTrace, ModelClient, Tracer, TraceScope
from mkc.models.config import ModelsConfig, Price
from mkc.models.prompt_catalog import ResolvedPrompt
from mkc.models.types import (
    Image,
    Message,
    ModelConfigError,
    ModelReply,
    Provider,
    ReplayMiss,
    Role,
    ToolSpec,
)

CANDIDATES_FILE = eval_path("e6", "candidates.yaml")  # MKC-626: MKC_EVAL_DIR

E6_ROLES: tuple[Role, ...] = ("extract_vision", "infer_lbs")
"""The roles E6 compares: the ones the MKC-31 metrics (E1, E2) score."""

Status = Literal["ran", "max_eur", "replay_miss", "model_error", "run_stopped"]

MakeClient = Callable[[ModelsConfig, Sequence[Tracer]], ModelClient]
Extract = Callable[[ModelClient, Sequence[str]], Mapping[str, Any]]


# --- the candidate file -------------------------------------------------------------------


class Candidate(BaseModel):
    """One model for one role; `price` in USD per million tokens, as in `models.yaml`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    provider: Provider
    model: str = Field(min_length=1)
    price: Price | None = None

    @field_validator("model")
    @classmethod
    def _no_contributor(cls, model: str) -> str:
        if "-contributor" in model:
            raise ValueError(f"{model}: a -contributor model may train on prompts; never used")
        return model

    @property
    def id(self) -> str:
        return f"{self.provider}:{self.model}"


class Candidates(BaseModel):
    """The subset (`split`, `keys`) and the candidates per role, in file order."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    split: Literal["dev"]
    keys: list[str] = Field(min_length=1)
    roles: dict[str, list[Candidate]] = Field(min_length=1)

    @field_validator("keys")
    @classmethod
    def _unique_keys(cls, keys: list[str]) -> list[str]:
        if len(set(keys)) != len(keys):
            raise ValueError("a key is named twice")
        return keys

    @field_validator("roles")
    @classmethod
    def _known_roles(cls, roles: dict[str, list[Candidate]]) -> dict[str, list[Candidate]]:
        for role, candidates in roles.items():
            if role not in E6_ROLES:
                raise ValueError(f"role {role!r}: E6 compares {', '.join(E6_ROLES)}")
            if not candidates:
                raise ValueError(f"role {role!r} has no candidate")
            ids = [c.id for c in candidates]
            if len(set(ids)) != len(ids):
                raise ValueError(f"role {role!r} names a model twice")
        return roles


def load_candidates(path: Path) -> Candidates:
    """Read and check a candidate file; every problem is a `ValueError` (or `OSError`)."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError(f"{path} is not valid YAML: {error}") from error
    try:
        return Candidates.model_validate(data)
    except ValidationError as error:
        raise ValueError(f"{path}: {error}") from error


def candidate_config(config: ModelsConfig, role: str, candidate: Candidate) -> ModelsConfig:
    """A copy of `config` with `role` on the candidate (and its price, when it has one)."""
    data = config.model_dump()
    data["roles"][role] = {"provider": candidate.provider, "model": candidate.model}
    if candidate.price is not None:
        data["prices"].setdefault(candidate.provider, {})[candidate.model] = (
            candidate.price.model_dump()
        )
    return ModelsConfig.model_validate(data)


def check_prices(candidates: Candidates, config: ModelsConfig) -> None:
    """Refuse a candidate without a price (in the file or in `config`): its cost would be
    unknown, never 0."""
    unpriced = [
        c.id
        for cands in candidates.roles.values()
        for c in cands
        if c.price is None and c.model not in config.prices.get(c.provider, {})
    ]
    if unpriced:
        raise ModelConfigError(
            f"no price for {', '.join(unpriced)}: give one in the candidate file"
        )


# --- the guard: the cap, and what each call cost -------------------------------------------


class CapReached(Exception):
    """The next call could pass `max_eur`; it was not made."""


class RunStopped(Exception):
    """The extraction arm's run did not settle (a run limit, `model_unavailable`, items left
    queued or running); the message is the stop reason (ruling A17)."""


@dataclass
class _Budget:
    max_eur: float | None
    spent: float = 0.0
    held: float = 0.0
    """The bounds of the calls in flight (ruling A19): a call the harness abandoned at the
    turn deadline keeps its bound here until it returns."""
    stopped: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock)


@dataclass
class _Meter:
    """The candidate's call traces: calls, cost, latency, the dearest call per role, and the
    prompt versions the calls sent (MKC-595.14)."""

    config: ModelsConfig
    budget: _Budget
    calls: int = 0
    cost: float = 0.0
    latency_ms: int = 0
    modes: set[str] = field(default_factory=set)
    models: list[str] = field(default_factory=list)
    dearest: dict[str, float] = field(default_factory=dict)
    widest_output: dict[str, float] = field(default_factory=dict)
    prompt_versions: set[str] = field(default_factory=set)

    def __call__(self, trace: CallTrace) -> None:
        self.modes.add(trace.mode)
        if trace.prompt_version:
            self.prompt_versions.add(trace.prompt_version)
        if trace.model_id not in self.models:
            self.models.append(trace.model_id)
        if trace.usage is None:
            return  # a failed call: no usage, no cost known
        cost = trace.usage.cost_eur
        target = self.config.roles[trace.role]
        output = self.config.cost_eur(target.provider, target.model, 0, trace.usage.output_tokens)
        self.calls += 1
        self.cost += cost
        self.latency_ms += trace.latency_ms
        with self.budget.lock:
            self.budget.spent += cost
        self.dearest[trace.role] = max(self.dearest.get(trace.role, 0.0), cost)
        self.widest_output[trace.role] = max(self.widest_output.get(trace.role, 0.0), output)

    def charge(self, bound: float) -> None:
        """A call that failed without usage may still be billed: charge its bound (A18)."""
        self.cost += bound
        with self.budget.lock:
            self.budget.spent += bound

    def projection(self, role: Role, size: int) -> float:
        """An upper bound of the next call of `role` whose request is `size` bytes."""
        target = self.config.roles[role]
        bound = self.config.cost_eur(target.provider, target.model, size, 0)
        bound += self.widest_output.get(role, 0.0)
        return max(bound, self.dearest.get(role, 0.0))


PIXELS_PER_TOKEN = 750
"""An image's input tokens are at most ceil(width x height / 750): Anthropic's published
estimate, an upper bound for the other candidates' tiling (ruling A12)."""

_SOF = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
"""JPEG start-of-frame markers (not DHT, JPG or DAC)."""


_PNG = bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])
_JPEG = bytes([0xFF, 0xD8])


def image_size(data: bytes) -> tuple[int, int] | None:
    """(width, height) from a PNG's IHDR or a JPEG's start-of-frame segment; None when the
    header can't be read."""
    if data[:8] == _PNG and data[12:16] == b"IHDR" and len(data) >= 24:
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if data[:2] != _JPEG:
        return None
    at = 2
    while at + 4 <= len(data):
        if data[at] != 0xFF:
            return None
        marker = data[at + 1]
        if marker == 0xFF:  # fill byte
            at += 1
            continue
        if marker in (0x01, *range(0xD0, 0xD8)):  # no length
            at += 2
            continue
        length = int.from_bytes(data[at + 2 : at + 4], "big")
        if marker in _SOF:
            if at + 9 > len(data):
                return None
            height = int.from_bytes(data[at + 5 : at + 7], "big")
            width = int.from_bytes(data[at + 7 : at + 9], "big")
            return width, height
        if length < 2:
            return None
        at += 2 + length
    return None


def image_tokens(image: Image) -> int:
    """An upper bound of the image's input tokens: by its pixels when its header gives the
    size, else its bytes (a token is at least one byte)."""
    size = image_size(image.data)
    if size is None:
        return len(image.data)
    width, height = size
    return -(-width * height // PIXELS_PER_TOKEN)


def _size(messages: Sequence[Message], extra: str = "") -> int:
    """An upper bound of the request's input tokens: every message as JSON in bytes, each
    of its images by `image_tokens`, and the tools or schema sent with it in bytes."""
    size = len(extra.encode("utf-8"))
    for message in messages:
        size += len(message.model_dump_json(exclude={"images"}).encode("utf-8"))
        size += sum(image_tokens(i) for i in message.images)
    return size


class _Guarded:
    """The candidate's client as its arm sees it: each method checks the cap first, and the
    errors of each call are noted (the harness swallows them)."""

    def __init__(self, client: ModelClient, meter: _Meter) -> None:
        self._client = client
        self._meter = meter
        self.refused = False
        self.replay_miss = False
        self.setup_error: ModelConfigError | None = None
        self.call_error: str | None = None
        self.failed_calls = 0
        self.raised: BaseException | None = None
        """The last error a call raised, so `run_e6` takes only that one for a model's."""

    @property
    def config(self) -> ModelsConfig:
        return self._client.config

    def prompt(self, prompt_id: str) -> ResolvedPrompt:
        """The candidate client's prompt (its file default: E6 builds no store)."""
        return self._client.prompt(prompt_id)

    def chat(
        self, role: Role, messages: Sequence[Message], *, scope: TraceScope | None = None,
        prompt_version: str | None = None,
    ) -> ModelReply:  # fmt: skip
        return self._call(
            role, _size(messages),
            lambda: self._client.chat(role, messages, scope=scope, prompt_version=prompt_version),
        )  # fmt: skip

    def chat_with_tools(
        self, role: Role, messages: Sequence[Message], tools: Sequence[ToolSpec],
        *, scope: TraceScope | None = None, prompt_version: str | None = None,
    ) -> ModelReply:  # fmt: skip
        schemas = "".join(str(t.args.model_json_schema()) + t.name + t.description for t in tools)
        return self._call(
            role, _size(messages, schemas),
            lambda: self._client.chat_with_tools(role, messages, tools, scope=scope,
                                                 prompt_version=prompt_version),
        )  # fmt: skip

    def vision(
        self, role: Role, messages: Sequence[Message], images: Sequence[Image],
        *, scope: TraceScope | None = None, prompt_version: str | None = None,
    ) -> ModelReply:  # fmt: skip
        size = _size(messages) + sum(image_tokens(i) for i in images)
        return self._call(
            role, size,
            lambda: self._client.vision(role, messages, images, scope=scope,
                                        prompt_version=prompt_version),
        )  # fmt: skip

    def chat_structured(
        self, role: Role, messages: Sequence[Message], schema: type[BaseModel],
        *, scope: TraceScope | None = None, method: str | None = None,
        prompt_version: str | None = None,
    ) -> ModelReply:  # fmt: skip
        return self._call(
            role, _size(messages, str(schema.model_json_schema())),
            lambda: self._client.chat_structured(role, messages, schema, scope=scope,
                                                 method=method, prompt_version=prompt_version),
        )  # fmt: skip

    def _call(self, role: Role, size: int, call: Callable[[], ModelReply]) -> ModelReply:
        budget = self._meter.budget
        bound = self._meter.projection(role, size)
        with budget.lock:
            if budget.stopped:
                self.refused = True
                raise CapReached("the cost cap was reached before this call")
            projected = budget.spent + budget.held + bound
            if budget.max_eur is not None and projected > budget.max_eur:
                budget.stopped = self.refused = True
                raise CapReached(
                    f"the next {role} call could reach EUR {projected:.6f}, over max_eur "
                    f"{budget.max_eur}"
                )
            budget.held += bound
        try:
            return call()
        except ReplayMiss as error:
            self.replay_miss, self.raised = True, error
            raise
        except ModelConfigError as error:
            self.setup_error = self.raised = error
            raise
        except Exception as error:
            self.call_error, self.raised = type(error).__name__, error
            self.failed_calls += 1
            self._meter.charge(bound)
            raise
        finally:
            with budget.lock:
                budget.held -= bound


# --- the run ------------------------------------------------------------------------------


NOTES = (
    "E6 compares candidate models per role on a fixed dev subset; the choice of a model per "
    "role, the live run and its spend are MKC-365's, not made here.",
    "extract_vision: E1 exact match of the candidate's drafts against the verified gold. "
    "infer_lbs: E2 on the gold with its printed codes masked (code computes the candidates, "
    "the model writes rationales: decision 106).",
    "cost_eur: every call of the candidate's pass at the candidate's price (the provider's "
    "own cost is not reported by the model client); latency_ms: the mean per call, 0 on "
    "replay.",
)


def _accuracy(
    role: str,
    client: ModelClient,
    gold: Mapping[str, Any],
    extract: Extract,
    outputs: dict[str, Any],
) -> Any:
    """The candidate's scores; what it produced per concept goes into `outputs` as it comes
    (MKC-620.1: extraction, the draft per gold key; LBS, per E2 case, the masked facts and
    each inferred code with its rationale), for the judge pass."""
    if role == "extract_vision":
        drafts = extract(client, list(gold))
        outputs.update({k: _plain(body) for k, body in drafts.items()})
        return extract_scores(gold, drafts)
    cases = e2.e2_cases(gold)
    keys = {id(case.draft): case.key for case in cases}
    model = e2.model_infer(client)

    def infer_codes(draft: Any) -> list[str]:
        found = model.answer(draft)
        if found:
            outputs[keys[id(draft)]] = {
                "facts": draft.model_dump(mode="json"),
                "codes": infer.as_json(found),
            }
        return [c.code for c in found]

    result = e2.run_e2(cases, infer_codes)
    return {"top1": result.top1, "top2": result.top2, "recall": result.recall,
            "mean_set_size": result.mean_set_size}  # fmt: skip


def _f1(tp: int, fp: int, fn: int) -> float | None:
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None


def _sums(scores: Sequence[Any]) -> tuple[int, int, int]:
    return sum(s.tp for s in scores), sum(s.fp for s in scores), sum(s.fn for s in scores)


def _loose(note: object) -> str:
    """A footnote's letters and digits, casefolded: list marks and stops do not count."""
    return "".join(ch for ch in str(note).casefold() if ch.isalnum())


def _footnotes(payload: Mapping[str, Any] | None) -> list[str]:
    return [_loose(n) for n in (payload or {}).get("footnotes") or []]


def extract_scores(gold: Mapping[str, Any], drafts: Mapping[str, Any]) -> dict[str, Any]:
    """extract_vision's scores against the gold (MKC-641): E1 exact match (strict); exact
    match with `footnotes` left out (free text); footnote F1; and micro F1 over every E1
    field. The F1 scores compare footnotes by letters and digits, casefolded (production
    drafts differed from the gold only in list marks and stops). A gold key with no draft
    misses every score."""
    result = e1.score_e1(gold, drafts)
    rest = [
        c.drafted
        and all(s.fp == 0 and s.fn == 0 for n, s in c.score.fields.items() if n != "footnotes")
        for c in result.cases
    ]
    notes = [compare(_footnotes(gold[c.key]), _footnotes(drafts.get(c.key))) for c in result.cases]
    every = [
        *(s for c in result.cases for n, s in c.score.fields.items() if n != "footnotes"),
        *notes,
    ]
    return {
        "exact_match": result.summary.exact_match,
        "exact_match_no_footnotes": sum(rest) / len(rest) if rest else None,
        "footnotes_f1": _f1(*_sums(notes)),
        "fields_f1": _f1(*_sums(every)),
    }


def rescore(report: Mapping[str, Any], gold: Mapping[str, Any], *, source: str) -> dict[str, Any]:
    """A copy of an E6 report whose extract_vision cases that ran are scored again from their
    stored drafts (MKC-641; no model call). The gold is cut to the keys the report's cases
    drafted, which must be as many as the run's `set_sizes.keys`; every other field stays as
    it was."""
    if report.get("suite") != "e6":
        raise ValueError(f"not an E6 report: suite {report.get('suite')!r}")
    out: dict[str, Any] = json.loads(json.dumps(report))
    drafted = {str(k) for c in out.get("cases") or [] for k in c.get("outputs") or {}}
    cut = {k: v for k, v in gold.items() if k in drafted}
    size = (out.get("set_sizes") or {}).get("keys")
    if size is not None and len(cut) != size:
        raise ValueError(f"the run had {size} keys; its drafts and the gold share {len(cut)}")
    for case in out.get("cases") or []:
        if case.get("role") == "extract_vision" and case.get("accuracy") is not None:
            case["accuracy"] = extract_scores(cut, case.get("outputs") or {})
    out["notes"] = [
        *(out.get("notes") or []),
        f"MKC-641: extract_vision accuracy scored again from the stored drafts of {source} "
        "(exact match, exact match without footnotes, footnote F1, field F1); no model call.",
    ]
    return out


def _merge_case(first: dict[str, Any], later: Mapping[str, Any]) -> None:
    """`later`'s run of the same candidate into `first`: the drafts' union (a key drafted in
    both is refused), calls and cost added, the latency the calls' mean."""
    if first.get("status") != "ran" or later.get("status") != "ran":
        raise ValueError(f"{first['key']}: only runs that ran can be merged")
    outputs = dict(first.get("outputs") or {})
    for key, output in (later.get("outputs") or {}).items():
        if key in outputs:
            raise ValueError(f"{first['key']}: {key} drafted in two runs")
        outputs[key] = output
    calls = int(first["calls"]) + int(later["calls"])
    weighted = int(first["calls"]) * int(first["latency_ms"])
    weighted += int(later["calls"]) * int(later["latency_ms"])
    first.update(
        outputs=outputs,
        calls=calls,
        cost_eur=f"{float(first['cost_eur']) + float(later['cost_eur']):.6f}",
        latency_ms=round(weighted / calls) if calls else 0,
    )


def merge_reports(
    reports: Sequence[Mapping[str, Any]], *, sources: Sequence[str]
) -> dict[str, Any]:
    """One E6 report from several runs of the same split (MKC-641: the page shows the latest
    report of a suite). A candidate in two runs becomes one case whose drafts are the union;
    the accuracy is left for `rescore`. The notes name every source and every merged case."""
    if not reports or any(r.get("suite") != "e6" for r in reports):
        raise ValueError("give E6 reports only")
    for name in ("split", "model_mode"):
        if len({str(r.get(name)) for r in reports}) != 1:
            raise ValueError(f"the reports differ in {name}")
    cases: dict[str, dict[str, Any]] = {}
    merged: list[str] = []
    for report in reports:
        for case in report.get("cases") or []:
            key = str(case["key"])
            if key in cases:
                _merge_case(cases[key], case)
                merged.append(key)
            else:
                cases[key] = json.loads(json.dumps(case))
    drafted = {str(k) for c in cases.values() for k in c.get("outputs") or {}}
    largest = max(int((r.get("set_sizes") or {}).get("keys") or 0) for r in reports)
    if len(drafted) != largest:
        raise ValueError(f"the runs drafted {len(drafted)} keys; the largest run had {largest}")
    notes = list(dict.fromkeys(n for r in reports for n in r.get("notes") or []))
    notes.append(f"MKC-641: one report merged from {', '.join(sources)}; no model call.")
    notes += [f"MKC-641: {key}: the drafts of two runs (decision 299 reran it)." for key in merged]
    return {
        "suite": "e6",
        "split": reports[0].get("split"),
        "models": list(dict.fromkeys(str(c["model"]) for c in cases.values())),
        "prompt_versions": sorted({v for r in reports for v in r.get("prompt_versions") or []}),
        "model_mode": reports[0].get("model_mode"),
        "spend_eur": f"{sum(float(r.get('spend_eur') or 0) for r in reports):.6f}",
        "set_sizes": {
            "keys": len(drafted),
            "e2_cases": max(int((r.get("set_sizes") or {}).get("e2_cases") or 0) for r in reports),
            "candidates": len(cases),
        },
        "max_eur": sum(float(r.get("max_eur") or 0) for r in reports),
        "not_run": list(dict.fromkeys(k for r in reports for k in r.get("not_run") or [])),
        "notes": notes,
        "cases": list(cases.values()),
    }


def _plain(body: Any) -> Any:
    """A draft as plain JSON values (a model or a mapping)."""
    dump = getattr(body, "model_dump", None)
    return dump(mode="json") if callable(dump) else json.loads(json.dumps(body, default=str))


def run_e6(
    gold: Mapping[str, Mapping[str, Any]],
    candidates: Candidates,
    *,
    config: ModelsConfig,
    make_client: MakeClient,
    extract: Extract,
    max_eur: float | None = None,
) -> dict[str, Any]:
    """Each candidate's pass over `gold` in its role, and the report (plain JSON values).

    `make_client(config, tracers)` builds the client of one candidate from its config;
    `extract(client, keys)` is the extraction arm (key -> draft body). A setup error
    (`ModelConfigError`) ends the run and is raised."""
    if max_eur is not None and max_eur <= 0:
        raise ValueError("max_eur must be above 0")
    check_prices(candidates, config)
    budget = _Budget(max_eur)
    cases: list[dict[str, Any]] = []
    notes: list[str] = []
    modes: set[str] = set()
    sent: set[str] = set()
    models = [c.id for cands in candidates.roles.values() for c in cands]
    for role, cands in candidates.roles.items():
        for candidate in cands:
            own = candidate_config(config, role, candidate)
            meter = _Meter(own, budget)
            row_key = f"{role}:{candidate.id}"
            status: Status = "ran"
            accuracy: Any = None
            stopped: str | None = None
            outputs: dict[str, Any] = {}
            if budget.stopped:
                status = "max_eur"
            else:
                guarded = _Guarded(make_client(own, [meter]), meter)
                client = cast(ModelClient, guarded)
                try:
                    accuracy = _accuracy(role, client, gold, extract, outputs)
                except CapReached:
                    pass
                except RunStopped as stop:
                    stopped = str(stop)
                except Exception as error:
                    if error is not guarded.raised:
                        raise  # not a model call's error: a bug, never hidden
                if guarded.setup_error is not None:
                    raise guarded.setup_error
                if guarded.refused:
                    status, accuracy = "max_eur", None
                elif guarded.replay_miss:
                    status, accuracy = "replay_miss", None
                elif stopped is not None:
                    status, accuracy = "run_stopped", None
                    notes.append(f"{row_key}: run_stopped ({stopped}); not run.")
                elif guarded.call_error is not None:  # even when the arm swallowed it
                    status, accuracy = "model_error", None
                    calls = guarded.failed_calls
                    notes.append(
                        f"{row_key}: model_error ({calls} failed call{'s' if calls != 1 else ''}, "
                        f"last {guarded.call_error}); not run."
                    )
            modes |= meter.modes
            sent |= meter.prompt_versions
            models += [m for m in meter.models if m not in models]
            if status == "replay_miss":
                notes.append(f"{row_key}: replay_miss (no recorded reply); not run.")
            cases.append({
                "key": row_key, "role": role, "model": candidate.id, "status": status,
                "accuracy": accuracy, "calls": meter.calls, "cost_eur": f"{meter.cost:.6f}",
                "latency_ms": round(meter.latency_ms / meter.calls) if meter.calls else 0,
                "outputs": outputs if status == "ran" else {},
            })  # fmt: skip
    not_run = [c["key"] for c in cases if c["status"] != "ran"]
    if max_eur is not None:
        cut = [c["key"] for c in cases if c["status"] == "max_eur"]
        notes.append(
            f"max_eur {max_eur}: spent EUR {budget.spent:.6f}"
            + (f"; stopped before a call could pass it; not run: {', '.join(cut)}." if cut
               else "; every candidate ran.")
        )  # fmt: skip
    versions = sorted(sent | ({infer.PROMPT_VERSION} if "infer_lbs" in candidates.roles else set()))
    return {
        "suite": "e6",
        "split": candidates.split,
        "models": models,
        "prompt_versions": versions,
        "model_mode": "+".join(sorted(modes)) or "none",
        "spend_eur": f"{budget.spent:.6f}",
        "set_sizes": {
            "keys": len(gold),
            "e2_cases": len(e2.e2_cases(gold)),
            "candidates": len(cases),
        },
        "max_eur": max_eur,
        "not_run": not_run,
        "notes": [*NOTES, *notes],
        "cases": cases,
    }


# --- the CLI's extraction arm: a harness run per candidate ----------------------------------

_DRAFTED = frozenset(s.value for s in (ItemState.DRAFT_SAVED, ItemState.PENDING_APPROVAL,
                                       ItemState.APPROVED, ItemState.COMMITTED))  # fmt: skip


_SETTLED = frozenset({RunState.DONE.value, RunState.AWAITING_APPROVAL.value})
"""A run that ended in one of these processed every item (A17)."""


def item_key(spec: ItemSpec) -> str:
    """An item's gold key: `<task.operator_id>:<concept_key>` (as `mkc eval run` reads it)."""
    return concept_key(str(spec.task.get("operator_id")), spec.concept_key)


def harness_extract(
    sessions: sessionmaker[Session],
    items: Sequence[ItemSpec],
    process: Callable[[Sequence[ItemSpec], ModelClient], int],
) -> Extract:
    """The extraction arm of `mkc eval e6`: `process(specs, client)` runs the items of the
    keys asked for in a run of their own and returns its id; the drafts are those of its
    items that reached a draft (`draft_saved` or later). A key whose item failed has none
    (E1 scores it as a miss)."""

    def extract(client: ModelClient, keys: Sequence[str]) -> dict[str, Any]:
        wanted = set(keys)
        run_id = process([s for s in items if item_key(s) in wanted], client)
        found: dict[str, Any] = {}
        with sessions() as session:
            run = session.get_one(Run, run_id)
            states = set(session.scalars(select(Item.state).where(Item.run_id == run_id)))
            open_items = states & {ItemState.QUEUED.value, ItemState.RUNNING.value}
            if run.state not in _SETTLED or open_items:
                raise RunStopped(run.stop_reason or f"run {run.state}, items left unfinished")
            rows = session.scalars(select(Item).where(Item.run_id == run_id).order_by(Item.id))
            for row in rows:
                if row.state not in _DRAFTED:
                    continue
                body = session.scalars(
                    select(Draft.body).where(Draft.item_id == row.id).order_by(Draft.id.desc())
                ).first()
                if body is not None:
                    found[concept_key(str(row.task.get("operator_id")), row.concept_key)] = body
        return found

    return extract
