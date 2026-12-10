"""The E6 judge (MKC-620, the user's choices of 09.12.2026): Claude Fable 5.2 grades the E6
candidates' outputs beside the gold scores.

- **Role** `e6_judge` (`models.yaml`): `anthropic:claude-fable-5-2` on the Claude API, with
  its effort and output limit; 30-day retention, accepted by the user for public input only
  (the public Berlin PDF and the candidates' drafts).
- **Family rule:** the judge never grades a candidate of its own family (`check_family`, the
  rule of the E3 and E7 judges, design section 10).
- **Prompt** `prompts/e6_judge.v3.md` (MKC-667; v1 and v2 kept for the reports that name
  them): one blind call per concept and role, the candidates named A, B, ... in a shuffled
  order, no model names and no gold. For `lbs` it grades whether each code fits the facts,
  with the candidate structures of the Codeliste in a `structures` tag (MKC-661). For
  `extraction` it grades against the extractor's contract (MKC-667, decision 322): the drafts
  without `operator` and `source.document`, and the concept's meter-tech rows in a
  `meter_table` tag (`meter_tables`).
- **Printed** (MKC-661): each judged LBS code carries `printed`, whether the gold prints it.
  A fact from the gold, kept apart from the judge's verdict; the judge never sees it.
"""

import hashlib
import json
import random
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, ValidationError

from mkc.api.models_admin import family
from mkc.eval import e1
from mkc.eval.e3_judge import _data
from mkc.eval.e6 import PIXELS_PER_TOKEN, Candidate, image_size
from mkc.extraction.infer import OBJECT_KEYS
from mkc.models.client import ModelClient
from mkc.models.config import ModelsConfig
from mkc.models.prompt_catalog import INSTRUCTION, SYSTEM, ResolvedPrompt
from mkc.models.types import Image, Message, ModelConfigError, ModelError, Role

PROMPT_VERSION = "e6_judge.v3"
PROMPT_ID = "e6_judge"
ROLE: Role = "e6_judge"


def check_family(judge: tuple[str, str], candidates: Iterable[Candidate]) -> None:
    """Refuse (`ValueError`) any candidate of the judge's (provider, model) family."""
    own = family(*judge)
    same = [c.id for c in candidates if family(c.provider, c.model) == own]
    if same:
        raise ValueError(
            f"the judge {judge[0]}:{judge[1]} is of the {own} family, as are {', '.join(same)}: "
            "a judge never grades its own family"
        )


# --- MKC-620.3: the blind judge pass ---------------------------------------------------------

Grade = Literal["correct", "partly", "wrong", "invented"]
Verdict = Literal["follows", "weak", "unsupported"]
TASKS: dict[str, str] = {"extract_vision": "extraction", "infer_lbs": "lbs"}


class FieldGrade(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str
    grade: Grade
    reason: str = ""


class SystemFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system: str
    fields: list[FieldGrade]


class ExtractionGrades(BaseModel):
    """The judge's grades of one concept's drafts, per system and field."""

    model_config = ConfigDict(extra="forbid")
    systems: list[SystemFields]


class CodeVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    verdict: Verdict
    as_fact: bool
    reason: str = ""


class SystemCodes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system: str
    codes: list[CodeVerdict]


class LbsVerdicts(BaseModel):
    """The judge's verdicts on one concept's inferred codes, per system and code."""

    model_config = ConfigDict(extra="forbid")
    systems: list[SystemCodes]


SCHEMAS: dict[str, type[BaseModel]] = {
    "extract_vision": ExtractionGrades,
    "infer_lbs": LbsVerdicts,
}

Sources = Callable[[str], str]
"""A gold key -> the text of its concept's region on the operator's page."""

Tables = Callable[[str], list[dict[str, Any]]]
"""A gold key -> its concept's meter-tech rows, as `extract_tables` returns them (JSON)."""


def _letters(n: int) -> list[str]:
    return [chr(ord("A") + i) for i in range(n)]


def blind_order(role: str, key: str, models: Sequence[str]) -> dict[str, str]:
    """System letter -> model: `models` shuffled by a seed from the role and the key, so the
    same concept gives the same request (replay) and the order differs between concepts."""
    order = sorted(models)
    seed = int(hashlib.sha256(f"{role}|{key}".encode()).hexdigest()[:16], 16)
    random.Random(seed).shuffle(order)
    return dict(zip(_letters(len(order)), order, strict=True))


def _codes(output: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        {"code": c.get("code"), "condition": c.get("condition"), "rationale": c.get("rationale")}
        for c in output.get("codes") or []
    ]


def _structures(codes: Iterable[str]) -> list[dict[str, Any]]:
    """The Codeliste structures of `codes`, in its order, as `infer.user_text` shows them to
    `infer_lbs`: code, Bezeichnung and objects. A code not in the Codeliste has none."""
    from mkc.reference.lbs import load_lbs

    wanted = set(codes)
    return [
        {
            "code": s.code,
            "bezeichnung": s.bezeichnung,
            "objects": [{k: getattr(o, k) for k in OBJECT_KEYS} for o in s.objects],
        }
        for s in load_lbs()
        if s.code in wanted
    ]


def _graded(draft: Any) -> Any:
    """An extraction draft as the judge grades it (MKC-667, decision 322): no `operator` and no
    `source.document`, keys of the system and not content of the page. A copy."""
    if not isinstance(draft, Mapping):
        return draft
    shown = {k: v for k, v in draft.items() if k != "operator"}
    source = shown.get("source")
    if isinstance(source, Mapping):
        shown["source"] = {k: v for k, v in source.items() if k != "document"}
    return shown


def build_messages(
    role: str,
    systems: Mapping[str, str],
    outputs: Mapping[str, Any],
    context: str | Mapping[str, Any],
    prompt: ResolvedPrompt,
    *,
    meter_table: Sequence[Mapping[str, Any]] | None = None,
) -> list[Message]:
    """The blind request: the task, the context (source text or masked facts) and each
    system's output under its letter; for `lbs` also the structures of the codes the systems
    name (MKC-661); for `extraction` the concept's `meter_table` rows as given (MKC-667) and
    the drafts without their keys (`_graded`). No model name, no gold."""
    task = TASKS[role]
    tags = [prompt.part(INSTRUCTION), _data("task", task)]
    if role == "extract_vision":
        shown: dict[str, Any] = {s: _graded(outputs[m]) for s, m in systems.items()}
        tags += [_data("source", context), _data("meter_table", list(meter_table or []))]
    else:
        shown = {s: _codes(outputs[m]) for s, m in systems.items()}
        named = {str(c["code"]) for codes in shown.values() for c in codes if c.get("code")}
        tags += [_data("facts", context), _data("structures", _structures(named))]
    user = "\n\n".join([*tags, _data("outputs", shown)])
    return [Message(role="system", content=prompt.part(SYSTEM)), Message(role="user", content=user)]


@dataclass
class _Cap:
    max_eur: float
    spent: float = 0.0

    def bound(self, config: ModelsConfig, messages: Sequence[Message]) -> float:
        """Input text bytes as tokens (a token is at least one byte), each image by its pixels
        (ceil(width x height / 750), as E6; its bytes when the header can't be read), plus the
        output limit."""
        target = config.roles[ROLE]
        if target.max_output_tokens is None:
            raise ModelConfigError("the e6_judge role needs max_output_tokens for its cap")
        size = sum(len(m.content.encode("utf-8")) for m in messages)
        for m in messages:
            for image in m.images:
                found = image_size(image.data)
                size += -(-found[0] * found[1] // PIXELS_PER_TOKEN) if found else len(image.data)
        return config.cost_eur(target.provider, target.model, size, target.max_output_tokens)


def _concepts(
    reports: Sequence[Mapping[str, Any]],
) -> tuple[dict[tuple[str, str], dict[str, Any]], dict[tuple[str, str], dict[str, Any]]]:
    """(role, model) -> its E6 row; (role, key) -> {model: output}."""
    rows: dict[tuple[str, str], dict[str, Any]] = {}
    found: dict[tuple[str, str], dict[str, Any]] = {}
    for report in reports:
        for case in report.get("cases") or []:
            role, model = str(case["role"]), str(case["model"])
            if role not in TASKS:
                continue
            rows[(role, model)] = dict(case)
            for key, output in (case.get("outputs") or {}).items():
                found.setdefault((role, str(key)), {})[model] = output
    return rows, found


def run_judge(
    reports: Sequence[Mapping[str, Any]],
    client: ModelClient,
    *,
    sources: Sources,
    gold: Mapping[str, Mapping[str, Any]],
    max_eur: float,
    images: Callable[[str], Image | None] | None = None,
    tables: Tables | None = None,
) -> dict[str, Any]:
    """Grade every candidate's output in `reports` (E6 reports), blind, one call per concept
    and role; the report beside the gold scores (plain JSON values). `gold` is used only for
    the disagreement list, never sent. `tables` gives each extraction call its concept's
    meter-tech rows (`meter_tables`; none without it)."""
    if max_eur <= 0:
        raise ValueError("max_eur must be above 0")
    judge = client.role(ROLE)
    rows, concepts = _concepts(reports)
    check_family((judge.provider, judge.model), [_candidate(m) for _, m in rows])
    config = client.config
    target = config.roles[ROLE]
    cap = _Cap(max_eur)
    prompt = client.prompt(PROMPT_ID)
    sent: set[str] = set()
    results: list[dict[str, Any]] = []
    for (role, key), outputs in sorted(concepts.items()):
        systems = blind_order(role, key, list(outputs))
        entry: dict[str, Any] = {"role": role, "key": key, "systems": systems, "grades": {}}
        if role == "extract_vision":
            context: str | Mapping[str, Any] = sources(key)
            if not str(context).strip():
                # Nothing to grade against: a paid call could only say `invented`.
                results.append({**entry, "status": "no_source"})
                continue
        else:
            context = next(iter(outputs.values())).get("facts") or {}
        table = tables(key) if tables is not None and role == "extract_vision" else []
        messages = build_messages(role, systems, outputs, context, prompt, meter_table=table)
        picture = images(key) if images is not None and role == "extract_vision" else None
        if picture is not None:  # the rendered page beside its text (issue #620's scope)
            last = messages[-1]
            messages = [*messages[:-1], last.model_copy(update={"images": (*last.images, picture)})]
        bound = cap.bound(config, messages)
        if cap.spent + bound > cap.max_eur:
            results.append({**entry, "status": "max_eur"})
            continue
        try:
            reply = client.chat_structured(
                ROLE, messages, SCHEMAS[role], method="json_schema",
                prompt_version=prompt.version,
            )  # fmt: skip
        except ModelConfigError:
            raise
        except ModelError as error:
            cap.spent += bound  # it may have been billed (ruling A18)
            results.append({**entry, "status": "judge_error", "error": type(error).__name__})
            continue
        cap.spent += reply.usage.cost_eur
        sent.add(prompt.version)
        try:
            parsed = SCHEMAS[role].model_validate(reply.parsed)
        except ValidationError:
            results.append({**entry, "status": "judge_error", "error": "invalid reply"})
            continue
        judged = getattr(parsed, "systems", [])
        grades = {systems[s.system]: _plain_grades(s) for s in judged if s.system in systems}
        results.append({**entry, "status": "judged", "grades": grades})
    return _report(
        rows, results, gold, judge.model_id, target, cap, sorted(sent or {prompt.version})
    )


def _candidate(model_id: str) -> Candidate:
    provider, model = model_id.split(":", 1)
    return Candidate.model_validate({"provider": provider, "model": model})


def _plain_grades(system: BaseModel) -> list[dict[str, Any]]:
    items = getattr(system, "fields", None) or getattr(system, "codes", None) or []
    return [item.model_dump(mode="json") for item in items]


def _summary(role: str, graded: Sequence[Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    flat = [g for items in graded for g in items]
    if role == "extract_vision":
        grades = {g: sum(1 for x in flat if x["grade"] == g) for g in get_args(Grade)}
        return {"grades": grades, "share_correct": grades["correct"] / len(flat) if flat else None}
    verdicts = {v: sum(1 for x in flat if x["verdict"] == v) for v in get_args(Verdict)}
    return {"verdicts": verdicts, "as_fact": sum(1 for x in flat if x["as_fact"])}


def _disagreements(
    results: Sequence[Mapping[str, Any]],
    rows: Mapping[tuple[str, str], Mapping[str, Any]],
    gold: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Where the judge and gold part: an extraction draft gold finds exact but the judge
    faults (or the reverse); an LBS code gold prints but the judge finds unsupported, or one
    gold does not print but the judge finds it follows."""
    found: list[dict[str, Any]] = []
    for result in results:
        if result["status"] != "judged":
            continue
        role, key = result["role"], result["key"]
        payload = gold.get(key)
        if payload is None:
            continue
        for model, items in result["grades"].items():
            output = rows[(role, model)]["outputs"][key]
            if role == "extract_vision":
                exact = e1.score_e1({key: payload}, {key: output}).cases[0].passed
                clean = all(i["grade"] == "correct" for i in items)
                if exact != clean:
                    found.append({"role": role, "model": model, "key": key,
                                  "gold": "exact" if exact else "not exact",
                                  "judge": "all correct" if clean else "faults found"})  # fmt: skip
                continue
            printed = e1.stated_codes(payload)
            for item in items:
                code = item["code"]
                if (code in printed and item["verdict"] == "unsupported") or (
                    code not in printed and item["verdict"] == "follows"
                ):
                    found.append({"role": role, "model": model, "key": key, "code": code,
                                  "gold": "printed" if code in printed else "not printed",
                                  "judge": item["verdict"]})  # fmt: skip
    return found


def _with_printed(
    results: Sequence[Mapping[str, Any]], gold: Mapping[str, Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """`results` with `printed` on each judged LBS code (MKC-661): whether the gold prints it
    (`e1.stated_codes`). A fact beside the judge's verdict, never folded into it; none when
    the key has no gold. The inputs are not changed."""
    found: list[dict[str, Any]] = []
    for result in results:
        entry = dict(result)
        payload = gold.get(str(entry.get("key")))
        if entry.get("role") == "infer_lbs" and entry.get("status") == "judged" and payload:
            stated = e1.stated_codes(payload)
            entry["grades"] = {
                model: [{**item, "printed": str(item["code"]) in stated} for item in items]
                for model, items in (entry.get("grades") or {}).items()
            }
        found.append(entry)
    return found


def _report(
    rows: Mapping[tuple[str, str], Mapping[str, Any]],
    results: Sequence[Mapping[str, Any]],
    gold: Mapping[str, Mapping[str, Any]],
    judge_model: str,
    target: Any,
    cap: _Cap,
    versions: list[str],
) -> dict[str, Any]:
    results = _with_printed(results, gold)
    table = []
    for (role, model), case in rows.items():
        mine = [r for r in results if r["role"] == role and model in r["systems"].values()]
        graded = [
            r["grades"][model] for r in mine if r["status"] == "judged" and model in r["grades"]
        ]
        other = [r["status"] for r in mine if r["status"] != "judged"]
        status = "not_run" if case.get("status") != "ran" else (other[0] if other else "judged")
        table.append({"role": role, "model": model, "status": status,
                      "gold": case.get("accuracy"), "judge": _summary(role, graded),
                      "concepts": len(mine)})  # fmt: skip
    cases = [{"key": f"{r['role']}:{r['model']}", "status": r["status"], "gold": r["gold"],
              "judge": r["judge"]} for r in table]  # fmt: skip
    return {
        "suite": "e6-judge",
        "split": "dev",
        "models": [judge_model],
        "set_sizes": {"concepts": len(results), "rows": len(table)},
        "cases": cases,
        "judge": {
            "model": judge_model,
            "effort": target.effort,
            "max_output_tokens": target.max_output_tokens,
        },
        "prompt_versions": versions,
        "spend_eur": f"{cap.spent:.6f}",
        "max_eur": cap.max_eur,
        "rows": table,
        "concepts": list(results),
        "disagreements": _disagreements(results, rows, gold),
        "notes": [
            "Gold scores are the headline (E1 exact match, E2 top-1); the judge's grades sit "
            "beside them. Only the disagreements go to the user (MKC-620).",
            "The judge saw each concept once, the candidates named A, B, ... in a shuffled "
            "order, with no model names and no gold; `systems` maps the letters.",
        ],
    }


def page_sources(
    gold: Mapping[str, Mapping[str, Any]], pdf_of: Callable[[str, str | None], bytes | None]
) -> Sources:
    """A gold key -> the text of the operator's page that holds the concept: the gold's
    `source.page` (1-based) of the PDF it was cut from, `pdf_of(operator_id, digest)` with
    the gold's `source.document` (None when the gold has none: the operator's latest); ""
    when the page or the PDF is missing. The whole page, not a segmented region."""
    from mkc.extraction.text import page_lines

    def text(key: str) -> str:
        found = (gold.get(key) or {}).get("source") or {}
        page, digest = found.get("page"), found.get("document")
        if not isinstance(page, int):
            return ""
        pdf = pdf_of(key.partition(":")[0], digest if isinstance(digest, str) else None)
        if pdf is None:
            return ""
        try:
            return "\n".join(line.text for line in page_lines(pdf, page))
        except (IndexError, ValueError):
            return ""

    return text


def meter_tables(
    gold: Mapping[str, Mapping[str, Any]], pdf_of: Callable[[str, str | None], bytes | None]
) -> Tables:
    """A gold key `<operator>:<number>` -> the meter-tech rows of the gold's PDF (found as
    `page_sources` finds it) whose `concepts` name `<number>`, each as JSON with its `bands`
    (MKC-667); [] when the PDF is missing or holds no such table. Each PDF is read once."""
    from mkc.extraction.tables import extract_tables

    read: dict[tuple[str, str | None], list[dict[str, Any]]] = {}

    def rows(key: str) -> list[dict[str, Any]]:
        operator, _, number = key.partition(":")
        digest = ((gold.get(key) or {}).get("source") or {}).get("document")
        found = (operator, digest if isinstance(digest, str) else None)
        if found not in read:
            pdf = pdf_of(*found)
            try:
                table = extract_tables(pdf, "meter_tech") if pdf is not None else []
            except Exception:  # an unreadable PDF gives no rows, as a missing one
                table = []
            read[found] = [row.model_dump(mode="json") for row in table]
        return [row for row in read[found] if number in row["concepts"]]

    return rows


def pdf_reader(
    get: Callable[[str], bytes], latest: Callable[[str], str | None]
) -> Callable[[str, str | None], bytes | None]:
    """`(operator_id, digest) -> PDF` for `page_sources` and `page_images`: the gold's own PDF
    (`get("blob:sha256:<digest>")`), else the operator's latest fetched one (`latest`), since
    the eval Job may hold only the PDF it fetched (production's fetches live in a pod's cache unless
    Storage is set); None when neither is held."""
    from mkc.harness.blobs import PREFIX

    def read(digest: str | None) -> bytes | None:
        if digest is None:
            return None
        try:
            return get(PREFIX + digest)
        except KeyError:
            return None

    def pdf(operator_id: str, digest: str | None) -> bytes | None:
        return read(digest) or read(latest(operator_id))

    return pdf


PAGE_DPI = 100
"""The page image's resolution: an A4 page is about 827 x 1169 pixels, some 1300 tokens."""


def page_image(pdf: bytes, page: int, *, dpi: int = PAGE_DPI) -> Image | None:
    """The whole `page` (1-based) rendered as a PNG; None when the page is missing or the PDF
    can't be read."""
    import pypdfium2 as pdfium  # type: ignore[import-untyped]

    from mkc.extraction.render import PDFIUM_LOCK, render_region

    try:
        with PDFIUM_LOCK:
            document = pdfium.PdfDocument(pdf)
            try:
                if not 1 <= page <= len(document):
                    return None
                width, height = document[page - 1].get_size()
            finally:
                document.close()
        rendered = render_region(pdf, page, (0.0, 0.0, float(width), float(height)), dpi)
    except (pdfium.PdfiumError, ValueError):
        return None
    return Image(media_type="image/png", data=rendered.png)


def page_images(
    gold: Mapping[str, Mapping[str, Any]], pdf_of: Callable[[str, str | None], bytes | None]
) -> Callable[[str], Image | None]:
    """A gold key -> the image of the page `page_sources` reads; None when there is none."""

    def image(key: str) -> Image | None:
        found = (gold.get(key) or {}).get("source") or {}
        page, digest = found.get("page"), found.get("document")
        if not isinstance(page, int):
            return None
        pdf = pdf_of(key.partition(":")[0], digest if isinstance(digest, str) else None)
        return page_image(pdf, page) if pdf is not None else None

    return image


# --- MKC-620.5: the user's blind LBS calibration ---------------------------------------------


def _item_id(key: str, model: str, code: str) -> str:
    """An item's id: opaque in the form, so the user does not see the model."""
    return hashlib.sha256(f"{key}|{model}|{code}".encode()).hexdigest()[:16]


def calibration_form(
    reports: Sequence[Mapping[str, Any]], *, per_concept: int = 2
) -> dict[str, Any]:
    """`per_concept` LBS reasons per concept, chosen by a seed from the concept key, each with
    the masked facts and the code, no model and no grade; `verdict` is the user's to fill in
    (`follows`, `weak` or `unsupported`)."""
    _, concepts = _concepts(reports)
    items: list[dict[str, Any]] = []
    for (role, key), outputs in sorted(concepts.items()):
        if role != "infer_lbs":
            continue
        pool = [(m, c) for m in sorted(outputs) for c in _codes(outputs[m]) if c.get("code")]
        seed = int(hashlib.sha256(f"calibration|{key}".encode()).hexdigest()[:16], 16)
        random.Random(seed).shuffle(pool)
        for model, code in pool[:per_concept]:
            items.append({
                "id": _item_id(key, model, str(code["code"])), "key": key,
                "facts": outputs[model].get("facts") or {}, "code": code["code"],
                "rationale": code.get("rationale"), "verdict": None,
            })  # fmt: skip
    return {
        "about": "Label each reason blind before you see the judge's grades: write follows, "
        "weak or unsupported into its verdict (MKC-620).",
        "items": items,
    }


def agreement(form: Mapping[str, Any], judge_report: Mapping[str, Any]) -> dict[str, Any]:
    """The judge's agreement with the user's labels (`agreed`, `share`) and, apart from it,
    the agreement of the printed rule (`printed_agreed`, `printed_share`, MKC-661: a printed
    code -> `follows`, else `unsupported`; a `weak` label or an item with no `printed` never
    matches; both None when no item carries `printed`), over the same items; `pending` while
    none is labelled."""
    judged: dict[str, Mapping[str, Any]] = {}
    for concept in judge_report.get("concepts") or []:
        if concept.get("role") != "infer_lbs" or concept.get("status") != "judged":
            continue
        for model, items in (concept.get("grades") or {}).items():
            for item in items:
                judged[_item_id(concept["key"], model, str(item["code"]))] = item
    labelled = [i for i in form.get("items") or [] if i.get("verdict")]
    if not labelled:
        return {"status": "pending", "labelled": 0}
    compared = [i for i in labelled if i["id"] in judged]
    agreed = sum(1 for i in compared if judged[i["id"]]["verdict"] == i["verdict"])
    rule = {True: "follows", False: "unsupported"}
    marked = [i for i in compared if isinstance(judged[i["id"]].get("printed"), bool)]
    printed = sum(1 for i in marked if rule[judged[i["id"]]["printed"]] == i["verdict"])
    return {
        "status": "labelled",
        "labelled": len(compared),
        "agreed": agreed,
        "share": agreed / len(compared) if compared else None,
        # None for a report with no `printed` (written before MKC-661): rebuild it first.
        "printed_agreed": printed if marked else None,
        "printed_share": printed / len(compared) if marked else None,
    }


def merge_judges(
    judges: Sequence[Mapping[str, Any]],
    e6_report: Mapping[str, Any],
    gold: Mapping[str, Mapping[str, Any]],
    *,
    sources: Sequence[str],
) -> dict[str, Any]:
    """One judge report from several judge passes of the same judge (MKC-641; no model call):
    their per-concept entries, rebuilt into rows against `e6_report` (the merged, re-scored E6
    report). An entry not judged is dropped when other entries judged every one of its models
    for the same role and key; the entries keep their own letters."""
    if not judges or any(j.get("suite") != "e6-judge" for j in judges):
        raise ValueError("give E6 judge reports only")
    if len({json.dumps(j.get("judge"), sort_keys=True) for j in judges}) != 1:
        raise ValueError("the reports come from different judge settings")
    entries = [dict(e) for j in judges for e in j.get("concepts") or []]
    judged = {
        (e["role"], e["key"], model)
        for e in entries
        if e.get("status") == "judged"
        for model in e.get("grades") or {}
    }
    kept = [
        e
        for e in entries
        if e.get("status") == "judged"
        or any((e["role"], e["key"], m) not in judged for m in e["systems"].values())
    ]
    rows, _ = _concepts([e6_report])
    missing = {(e["role"], m) for e in kept for m in e["systems"].values()} - set(rows)
    if missing:
        raise ValueError(f"not in the E6 report: {sorted(missing)}")
    setting = judges[0]["judge"]
    cap = _Cap(sum(float(j.get("max_eur") or 0) for j in judges))
    cap.spent = sum(float(j.get("spend_eur") or 0) for j in judges)
    target = SimpleNamespace(
        effort=setting.get("effort"), max_output_tokens=setting.get("max_output_tokens")
    )
    versions = sorted({v for j in judges for v in j.get("prompt_versions") or []})
    report = _report(rows, kept, gold, str(setting["model"]), target, cap, versions)
    report["notes"].append(
        f"MKC-641: one report merged from {', '.join(sources)}, rebuilt against the merged E6 "
        f"report; {len(entries) - len(kept)} entries not judged were superseded; no model call."
    )
    report["calibration"] = agreement({}, report)
    return report
