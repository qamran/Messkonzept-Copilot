"""The run CLI: `mkc run start|resume|status|inspect` (MKC-20.4, feature 26, decision 60).

- `start` creates a run (`running`, in its mode) and its `queued` items: with `--operator`,
  from the operator's catalogue (fetched and segmented by the run-level operations, one item
  per concept region, MKC-21); with `--items`, from a synthetic items file. The worker picks
  it up; with `--inline` the CLI claims that run with a lease and processes it here.
- `resume` brings a `stopped` run back to `running` (stop reason and wall clock cleared;
  steps and cost keep counting from the stored turns).
- `status` and `inspect` read the run, its items, turns and `run_log`.
- Fault plans (`--faults FILE --plan NAME`) only come in here, never from a setting, and
  only with `--inline` (the worker never injects). An injected kill exits with 137 after the
  lease is released, so `resume` can go on at once; so does Ctrl-C, with 130.
- `start --inline` creates the run leased to this process, so no worker takes it first;
  `resume --inline` leases it in the resume's own transaction and refuses (exit 1, naming
  the holder) a run whose lease another owner holds and has not expired (MKC-457, decision
  174). An error after that lease's commit, before or while the run is processed, releases
  it; a run another owner took while the executor was built is refused naming the holder
  (MKC-487, decision 204).

Exit codes: 0 done (or `awaiting_approval`), 1 refused (no such run, wrong state, leased
elsewhere), 2 bad input, 3 an inline run ended `stopped`, 4 an inline run was left `running`
(or `waiting_for_database`) after an error the executor caught, 130 interrupted (Ctrl-C),
137 killed by a fault plan (MKC-436, decision 172).
"""

from collections import Counter
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any

import typer
import yaml
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.config import Settings, get_settings
from mkc.db.models import Item, Run, RunLog, Turn
from mkc.db.session import get_engine
from mkc.extraction.operations import DocumentOps
from mkc.extraction.storage import LOCAL_CACHE_DIR
from mkc.harness.faults import FaultInjector, InjectedKill, load_fault_plans
from mkc.harness.limits import run_usage
from mkc.harness.mode import HarnessMode
from mkc.harness.start import (
    CannotResume,
    ItemSpec,
    LeasedElsewhere,
    NoSuchRun,
    RunOperationError,
    resume_run,
    start_run,
)
from mkc.harness.states import RunState
from mkc.harness.storage import FileBlobStore, storage_from_settings
from mkc.models.client import ModelClient
from mkc.worker.executor import default_owner
from mkc.worker.lease import release_lease
from mkc.worker.main import build_executor

app = typer.Typer(no_args_is_help=True, help="Messkonzept-Copilot command line.")
run_app = typer.Typer(no_args_is_help=True, help="Start, resume and inspect runs.")
app.add_typer(run_app, name="run")

KILLED = 137
STOPPED = 3
"""An inline run that ended `stopped` (a limit, a setup error)."""
LEFT_RUNNING = 4
"""An inline run left `running` or `waiting_for_database` (an error the executor caught)."""
INTERRUPTED = 130


def make_client(settings: Settings, tracers: Sequence[Any]) -> ModelClient:
    """The model client of an inline run (tests replace it with a fake)."""
    return ModelClient.from_settings(settings, tracers=tracers)


def make_documents(settings: Settings, sessions: sessionmaker[Session]) -> DocumentOps:
    """The run-level document operations: PDFs go to Supabase Storage when it is configured,
    else to the gitignored local cache (tests replace this with fakes)."""
    store = storage_from_settings(settings) or FileBlobStore(LOCAL_CACHE_DIR)
    return DocumentOps(sessions, store)


_ITEMS = TypeAdapter(list[ItemSpec])

ItemsOpt = Annotated[Path | None, typer.Option("--items", help="YAML list of items.")]
OperatorOpt = Annotated[
    str | None, typer.Option("--operator", help="Fetch and segment this operator's catalogue.")
]
ModeOpt = Annotated[HarnessMode | None, typer.Option(help="Default: MKC_HARNESS_MODE.")]
InlineOpt = Annotated[bool, typer.Option("--inline", help="Process the run here.")]
FaultsOpt = Annotated[Path | None, typer.Option("--faults", help="YAML fault plans (E4).")]
PlanOpt = Annotated[str | None, typer.Option("--plan", help="The plan's name in --faults.")]


def _fail(message: str, code: int) -> typer.Exit:
    typer.echo(message, err=True)
    return typer.Exit(code)


def _sessions() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine())


def _injector(faults: Path | None, plan: str | None) -> FaultInjector | None:
    if faults is None and plan is None:
        return None
    if faults is None or plan is None:
        raise _fail("--faults and --plan go together", 2)
    try:
        plans = load_fault_plans(faults)
    except (OSError, ValueError, yaml.YAMLError) as error:
        raise _fail(f"fault file {faults}: {error}", 2) from error
    if plan not in plans:
        raise _fail(f"no plan {plan!r} in {faults} (plans: {', '.join(sorted(plans))})", 2)
    return FaultInjector(plans[plan])


def _read_items(path: Path) -> list[ItemSpec]:
    try:
        return _ITEMS.validate_python(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, ValidationError, yaml.YAMLError) as error:
        raise _fail(f"items file {path}: {error}", 2) from error


def _cli_owner() -> str:
    return f"cli-{default_owner()}"


def _no_faults_without_inline(injector: FaultInjector | None, inline: bool) -> None:
    if injector is not None and not inline:
        raise _fail("--faults and --plan need --inline: the worker never injects faults", 2)


def _release(sessions: sessionmaker[Session], run_id: int, owner: str) -> None:
    with sessions.begin() as session:
        release_lease(session, run_id, owner=owner)


@contextmanager
def _released_on_error(run_id: int, owner: str | None) -> Iterator[None]:
    """After an inline lease's commit: any error until the command ends releases `owner`'s
    lease, also one before `_process`'s own `try` (MKC-487, decision 204). Releasing twice is
    harmless: only the owner's lease is freed. A release that fails never replaces the error
    that ended the command: it goes to stderr and onto that error as a note (MKC-508,
    decision 260)."""
    try:
        yield
    except BaseException as error:
        if owner is not None:
            try:
                _release(_sessions(), run_id, owner)
            except Exception as failed:
                note = f"releasing run {run_id}'s lease ({owner}) failed: {failed!r}"
                typer.echo(note, err=True)
                error.add_note(note)
        raise


def _holder_refusal(sessions: sessionmaker[Session], run_id: int) -> typer.Exit:
    """Exit 1 for a run the executor could not claim, naming who holds its lease."""
    with sessions() as session:
        run = session.get(Run, run_id)
        if run is None:
            return _fail(f"no run {run_id}", 1)
        holder, state = run.lease_owner, run.state
    if holder is not None:
        return _fail(f"run {run_id} is leased by {holder}; not processed here", 1)
    return _fail(f"run {run_id} is {state}; not claimable here", 1)


def _process(
    settings: Settings, run_id: int, faults: FaultInjector | None, owner: str | None = None
) -> None:
    """Claim `run_id` with this process's lease (`owner`, which may hold it already) and run
    it here; report how it ended. Any error releases the lease."""
    settings = settings.model_copy(update={"worker_heartbeat_file": ""})  # not the worker's
    sessions = _sessions()
    owner = owner or _cli_owner()

    def release() -> None:
        _release(sessions, run_id, owner)

    resume = f"resume with `mkc run resume {run_id}`"
    try:
        executor = build_executor(
            settings, sessions, make_client=make_client, owner=owner, faults=faults
        )
        with executor:
            claimed = executor.run_once(run_id)
    except InjectedKill as kill:
        release()
        raise _fail(f"run {run_id}: {kill}; {resume}", KILLED) from kill
    except KeyboardInterrupt as stop:
        release()
        raise _fail(f"run {run_id}: interrupted; {resume}", INTERRUPTED) from stop
    except BaseException:
        release()
        raise
    if not claimed:
        release()
        raise _holder_refusal(sessions, run_id)
    with sessions() as session:
        run = session.get_one(Run, run_id)
        state, stop_reason = RunState(run.state), run.stop_reason
    release()  # the executor released it already unless it left the run running
    reason = f" ({stop_reason})" if stop_reason else ""
    typer.echo(f"run {run_id}: {state.value}{reason}")
    if state is RunState.STOPPED:
        raise typer.Exit(STOPPED)
    if state in (RunState.RUNNING, RunState.WAITING_FOR_DATABASE):
        raise typer.Exit(LEFT_RUNNING)


@run_app.command()
def start(
    items: ItemsOpt = None,
    operator: OperatorOpt = None,
    mode: ModeOpt = None,
    inline: InlineOpt = False,
    faults: FaultsOpt = None,
    plan: PlanOpt = None,
) -> None:
    """Create a run with one queued item per concept of --operator or per --items entry."""
    if (items is None) == (operator is None):
        raise _fail("give exactly one of --operator and --items", 2)
    settings = get_settings()
    specs = _read_items(items) if items is not None else None
    injector = _injector(faults, plan)
    _no_faults_without_inline(injector, inline)
    owner = _cli_owner() if inline else None
    try:
        started = start_run(
            settings, _sessions(), mode=mode or settings.harness_mode,
            make_documents=make_documents, specs=specs, operator=operator,
            lease_owner=owner, lease_seconds=settings.worker_lease_seconds,
        )  # fmt: skip
    except RunOperationError as error:  # the new run rolled back
        raise _fail(str(error), 1) from error
    with _released_on_error(started.run_id, owner):
        if (doc := started.document) is not None:
            new = ", a new edition" if doc.new_edition else ""
            typer.echo(
                f"{doc.operator}: edition {doc.edition}{new}, sha256 {doc.sha256}, "
                f"{doc.page_count} pages, {doc.concepts} concepts"
            )
        typer.echo(
            f"run {started.run_id} created (mode {started.mode.value}): {started.items} items"
        )
        if inline:
            _process(settings, started.run_id, injector, owner)


@run_app.command()
def resume(
    run_id: int, inline: InlineOpt = False, faults: FaultsOpt = None, plan: PlanOpt = None
) -> None:
    """Bring a stopped run back to running; with --inline, lease it in the same transaction
    and process it here."""
    injector = _injector(faults, plan)
    _no_faults_without_inline(injector, inline)
    settings = get_settings() if inline else None
    owner = _cli_owner() if inline else None
    lease_seconds = settings.worker_lease_seconds if settings is not None else None
    try:
        with _sessions().begin() as session:
            before, reason = resume_run(
                session, run_id, lease_owner=owner, lease_seconds=lease_seconds
            )
    except (NoSuchRun, CannotResume, LeasedElsewhere) as error:  # rolled back: nothing changed
        raise _fail(str(error), 1) from error
    with _released_on_error(run_id, owner):
        if before == RunState.STOPPED.value:
            typer.echo(f"run {run_id} was stopped ({reason}); resuming")
        if settings is not None:
            _process(settings, run_id, injector, owner)


@run_app.command()
def status(run_id: int) -> None:
    """State, mode, items per state, usage and lease of a run."""
    with _sessions()() as session:
        run = _run(session, run_id)
        counts = Counter(session.scalars(select(Item.state).where(Item.run_id == run_id)))
        lease = f"{run.lease_owner} until {run.lease_expires_at}" if run.lease_owner else "free"
        typer.echo(f"run {run_id}: {run.state} (mode {run.mode})")
        typer.echo(f"stop reason: {run.stop_reason or '-'}")
        typer.echo("items: " + (", ".join(f"{s} {n}" for s, n in sorted(counts.items())) or "-"))
        if run.mode == HarnessMode.BASELINE:  # no turn rows, no start time: read run_log
            calls, cost = session.execute(
                select(func.count(RunLog.id), func.coalesce(func.sum(RunLog.cost_eur), 0)).where(
                    RunLog.run_id == run_id, RunLog.kind == "model"
                )
            ).one()
            typer.echo(f"usage (baseline, from run_log, all attempts): model calls {calls}, "
                       f"cost {Decimal(cost or 0):.4f} EUR")  # fmt: skip
        else:
            usage = run_usage(session, run_id)
            typer.echo(f"usage: steps {usage.steps}, cost {usage.cost_eur:.4f} EUR, "
                       f"wall {usage.wall_s:.1f} s")  # fmt: skip
        typer.echo(f"lease: {lease}")


@run_app.command()
def inspect(
    run_id: int, item: Annotated[int | None, typer.Option(help="Show one item's turns.")] = None
) -> None:
    """Items with their turns and cost, the latest run_log rows, or one item's turns."""
    with _sessions()() as session:
        _run(session, run_id)
        if item is not None:
            _item_turns(session, run_id, item)
            return
        rows = session.execute(
            select(Item, func.count(Turn.id), func.coalesce(func.sum(Turn.cost_eur), 0))
            .outerjoin(Turn, Turn.item_id == Item.id)
            .where(Item.run_id == run_id)
            .group_by(Item.id)
            .order_by(Item.id)
        ).all()
        for it, turns, cost in rows:
            reason = f" ({it.failure_reason})" if it.failure_reason else ""
            typer.echo(f"item {it.id} {it.concept_key}: {it.state}{reason}, "
                       f"{turns} turns, {Decimal(cost):.4f} EUR")  # fmt: skip
        logs = session.scalars(
            select(RunLog).where(RunLog.run_id == run_id).order_by(RunLog.id.desc()).limit(20)
        ).all()
        typer.echo("run_log (latest 20):")
        for log in reversed(logs):
            ok = "ok" if log.ok else f"failed: {log.error or '-'}"
            typer.echo(f"  {log.kind} {log.name} item {log.item_id} step {log.step}: {ok}")


def _run(session: Session, run_id: int) -> Run:
    run = session.get(Run, run_id)
    if run is None:
        raise _fail(f"no run {run_id}", 1)
    return run


def _item_turns(session: Session, run_id: int, item_id: int) -> None:
    it = session.get(Item, item_id)
    if it is None or it.run_id != run_id:
        raise _fail(f"no item {item_id} in run {run_id}", 1)
    typer.echo(f"item {it.id} {it.concept_key}: {it.state}")
    run = session.get_one(Run, run_id)
    if run.mode == HarnessMode.BASELINE:
        typer.echo("baseline run: no turn rows (checkpoints off); see run_log in `inspect`")
        return
    turns = session.scalars(select(Turn).where(Turn.item_id == item_id).order_by(Turn.number))
    for turn in turns:
        calls = [f"{r['name']} {'ok' if _ok(r) else 'failed'}" for r in turn.tool_results]
        calls = calls or ["no tool call"]
        typer.echo(f"turn {turn.number}: {', '.join(calls)} ({turn.cost_eur} EUR)")


def _ok(entry: dict[str, Any]) -> bool:
    """A stored result is inline (`result`) or a blob ref (`result_ref`); both carry `ok`."""
    return bool((entry.get("result") or entry.get("result_ref") or {}).get("ok"))


# --- MKC-49: `mkc corpus` (lane D) --------------------------------------------------------
from mkc.rag.cli import corpus_app  # noqa: E402  (kept with its mount for parallel lanes)

app.add_typer(corpus_app, name="corpus")

# --- MKC-24: `mkc gold` (lane A2) ---------------------------------------------------------
from mkc.gold.cli import gold_app  # noqa: E402  (kept with its mount for parallel lanes)

app.add_typer(gold_app, name="gold")

# --- MKC-30: `mkc catalogue` (lane A) -----------------------------------------------------
from mkc.extraction.catalogue import (  # noqa: E402  (kept with its mount for parallel lanes)
    CatalogueError,
    export_records,
    import_records,
)

catalogue_app = typer.Typer(no_args_is_help=True, help="Export and import the catalogue.")
app.add_typer(catalogue_app, name="catalogue")


@catalogue_app.command("export")
def catalogue_export(
    out: Annotated[Path, typer.Option("--out", help="The JSON file to write.")],
) -> None:
    """Write every catalogue record as JSON (exit 1, no file, when one is not facts only)."""
    import json

    with _sessions()() as session:
        try:
            data = export_records(session)
        except CatalogueError as error:
            raise _fail("export refused: " + "; ".join(error.problems), 1) from error
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    typer.echo(f"{len(data['records'])} records written to {out}")


@catalogue_app.command("import")
def catalogue_import(path: Path) -> None:
    """Restore records from an export: all checked first, nothing stored when one fails."""
    import json

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise _fail(f"catalogue file {path}: {error}", 2) from error
    try:
        with _sessions().begin() as session:
            added = import_records(session, data)
    except CatalogueError as error:
        raise _fail("import refused, nothing stored: " + "; ".join(error.problems), 2) from error
    typer.echo(f"{added} records imported, {len(data['records']) - added} already stored")


# --- MKC-31: `mkc eval` (lane A) ----------------------------------------------------------
from datetime import datetime  # noqa: E402  (kept with its mount for parallel lanes)
from enum import StrEnum  # noqa: E402

from mkc.eval import runner as eval_runner  # noqa: E402
from mkc.eval.e2 import model_infer  # noqa: E402
from mkc.eval.report import REPORTS_DIR, regressions, write_report  # noqa: E402

eval_app = typer.Typer(no_args_is_help=True, help="Run the evals and compare their reports.")
app.add_typer(eval_app, name="eval")


class Suite(StrEnum):
    e1 = "e1"
    e2 = "e2"
    e9 = "e9"


class SplitSide(StrEnum):
    dev = "dev"
    test = "test"


@eval_app.command("run")
def eval_run(
    suite: Annotated[Suite, typer.Option("--suite", help="e1, e2 or e9.")],
    split: Annotated[SplitSide, typer.Option("--split", help="The gold side.")] = SplitSide.test,
    run: Annotated[int | None, typer.Option("--run", help="The stored run (e1, e9).")] = None,
    out: Annotated[Path, typer.Option("--out", help="The report folder.")] = REPORTS_DIR,
) -> None:
    """Write a versioned report. E1 and E9 read a stored run and make no model call; E2 calls
    the `infer_lbs` role through the model client (MKC_MODEL_MODE)."""
    if suite in (Suite.e1, Suite.e9) and run is None:
        raise _fail(f"{suite} needs --run (the stored run to score)", 2)
    settings = get_settings()
    sessions = _sessions()
    with sessions() as session:
        try:
            if suite == Suite.e1:
                assert run is not None
                store = make_documents(settings, sessions).store
                report = eval_runner.e1_report(session, run, split.value, store.get)
            elif suite == Suite.e9:
                assert run is not None
                report = eval_runner.e9_report(session, run, split.value)
            else:
                infer = model_infer(make_client(settings, ()))
                report = eval_runner.e2_report(session, split.value, infer)
        except eval_runner.UnknownRun as error:
            raise _fail(str(error), 1) from error
    json_path, md_path = write_report(report, out, now=datetime.now())
    typer.echo(f"{suite} on {split}: {json_path} and {md_path}")


@eval_app.command("diff")
def eval_diff(previous: Path, current: Path) -> None:
    """List the cases that passed in PREVIOUS and fail in CURRENT (exit 1 when there is one)."""
    import json

    try:
        before, now = (json.loads(p.read_text(encoding="utf-8")) for p in (previous, current))
    except (OSError, ValueError) as error:
        raise _fail(f"report: {error}", 2) from error
    regressed = regressions(before, now)
    if regressed:
        typer.echo(f"{len(regressed)} regressed: " + ", ".join(regressed))
        raise typer.Exit(1)
    typer.echo("no regression")


# --- MKC-37: `mkc advisor rules` (lane B) -------------------------------------------------
from mkc.advisor.cli import advisor_app  # noqa: E402  (kept with its mount for parallel lanes)

app.add_typer(advisor_app, name="advisor")


# --- MKC-48: `mkc eval e8` (lane C) -------------------------------------------------------


class E8Backend(StrEnum):
    llm = "llm"
    jev = "jev"


@eval_app.command("e8")
def eval_e8(
    split: Annotated[SplitSide, typer.Option("--split", help="The sets' side.")] = SplitSide.dev,
    backend: Annotated[
        list[E8Backend] | None, typer.Option("--backend", help="llm (default) and/or jev.")
    ] = None,
    sets: Annotated[Path | None, typer.Option("--sets", help="The sets' folder.")] = None,
    out: Annotated[Path, typer.Option("--out", help="The report folder.")] = REPORTS_DIR,
    pin: Annotated[bool, typer.Option("--pin", help="Tune the bands on dev and pin them.")] = False,
    precision: Annotated[float, typer.Option("--precision", min=0.0, max=1.0)] = 1.0,
) -> None:
    """E8, the decision layer on the labelled sets (MKC-48): accuracy, calibration, latency
    and spend per set and backend. `llm` runs through the model client (MKC_MODEL_MODE, so it
    replays); `jev` has no replay and runs only with MKC_MODEL_MODE=live. `--pin` writes the
    bands tuned on dev for each answering model into MKC_DECISION_BANDS_FILE."""
    from mkc.decision.client import DecisionClient
    from mkc.decision.llm import LlmDecisionModel
    from mkc.decision.thresholds import bands_path, pin_bands
    from mkc.eval import e8, e8_sets
    from mkc.models import providers
    from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config

    chosen = list(dict.fromkeys(backend or [E8Backend.llm]))
    settings = get_settings()
    if pin and split != SplitSide.dev:
        raise _fail("--pin tunes on the dev split only (--split dev)", 2)
    if E8Backend.jev in chosen and settings.model_mode != "live":
        raise _fail("jev has no replay: it runs only with MKC_MODEL_MODE=live", 2)
    folder = sets or e8_sets.SETS_DIR
    labelled = [e8_sets.load_set(folder / f"{name}.yaml") for name in e8_sets.SET_NAMES]
    problems = [p for s in labelled for p in e8_sets.check_set(s)]
    if problems:
        raise _fail("sets: " + "; ".join(problems), 2)
    rate = load_models_config(Path(settings.models_file or DEFAULT_MODELS_FILE)).eur_per_usd
    backends: dict[str, e8.Backend] = {}
    for name in chosen:
        if name == E8Backend.llm:
            meter = e8.TraceMeter()
            model = LlmDecisionModel(client=make_client(settings, [meter]))
            client = DecisionClient(model, classify=providers.classify_decision_error)
            backends[name.value] = e8.Backend(
                client=client, spend=meter.spend, prompt_versions=meter.prompt_versions
            )
        else:
            usd = e8.UsdMeter(eur_per_usd=rate)
            http = usd.http_client(timeout=settings.turn_timeout_seconds)
            jev = providers.build_decision_model(settings, http_client=http)
            client = DecisionClient(jev, classify=providers.classify_decision_error)
            backends[name.value] = e8.Backend(client=client, spend=usd.spend)
    result = e8.run_e8(labelled, backends, split=split.value)
    report = e8.e8_report(result, eur_per_usd=rate, mode=settings.model_mode)
    json_path, md_path = write_report(report, out, now=datetime.now())
    typer.echo(f"e8 on {split}: {json_path} and {md_path}")
    if pin:
        path = bands_path()
        for key in backends:
            tuned = e8.tune_bands(result, key, precision=precision)
            for model_id in result.models[key]:
                pin_bands(model_id, tuned, path)
                typer.echo(f"pinned {', '.join(sorted(tuned))} for {model_id} in {path}")


# --- MKC-39: `mkc eval e3` (lane B) -------------------------------------------------------


@eval_app.command("e3")
def eval_e3(
    split: Annotated[SplitSide, typer.Option("--split", help="The sets' side.")] = SplitSide.test,
    sets: Annotated[Path | None, typer.Option("--sets", help="The sets' folder.")] = None,
    out: Annotated[Path, typer.Option("--out", help="The report folder.")] = REPORTS_DIR,
    no_judge: Annotated[bool, typer.Option("--no-judge", help="Skip the LLM judge.")] = False,
    facts_from_text: Annotated[
        bool,
        typer.Option("--facts-from-text", help="Extract the facts from each scenario's text."),
    ] = False,
) -> None:
    """E3, the advisor on the scenario sets (MKC-39): top-1 concept, LBS accuracy, citation
    validity, question precision and the judge's scores, per operator. The advisor is
    `recommend` on each scenario's facts over this environment's rule table and approved
    catalogue (no model call); the judge runs through the model client (MKC_MODEL_MODE, so
    it replays). The sets are checked first. `--facts-from-text` (MKC-365.2, decision 326)
    first extracts the facts from the scenario's text as production does (the `facts` role
    and the decision client); a failed extraction is a failed case."""
    from mkc.advisor.explain import Recommendation, recommend
    from mkc.advisor.match import load_concepts
    from mkc.advisor.rules import load_rules
    from mkc.eval import e3, e3_judge, e3_sets
    from mkc.models.client import CallTrace
    from mkc.models.types import ModelConfigError

    folder = sets or e3_sets.SETS_DIR
    try:
        loaded = [e3_sets.load_set(path) for path in sorted(folder.glob("*.yaml"))]
    except ValueError as error:
        raise _fail(f"sets: {error}", 2) from error
    if not loaded:
        raise _fail(f"sets: no set file (*.yaml) in {folder}", 2)
    problems = [f"{s.operator}: {p}" for s in loaded for p in e3_sets.check_set(s)]
    if problems:
        raise _fail("sets: " + "; ".join(problems), 2)
    settings = get_settings()
    traces: list[CallTrace] = []
    judge: e3.Judge | None = None
    if not no_judge:
        try:
            e3_judge.load_prompt()
            client = make_client(settings, [traces.append])
        except ModelConfigError as error:
            raise _fail(f"judge: {error}", 2) from error

        def judge(scenario: e3_sets.Scenario, rec: Recommendation) -> e3_judge.Judgement:
            return e3_judge.judge(client, scenario, rec)

    with _sessions()() as session:
        rules = load_rules(session)
        concepts = [c for s in loaded for c in load_concepts(session, s.operator)]

    def advise(scenario: e3_sets.Scenario) -> Recommendation:
        return recommend(scenario.facts, rules=rules, concepts=concepts)

    advisor: e3.Advise = advise
    if facts_from_text:  # MKC-365.2 (ruling B3, decision 326): production's fact extraction
        from mkc.advisor.facts import extract_facts
        from mkc.decision.client import DecisionClient
        from mkc.models.types import ModelError

        try:
            facts_client = make_client(settings, [traces.append])  # counted in the report
            decisions = DecisionClient.from_settings(settings)  # its own client, as the api's
        except ModelError as error:
            raise _fail(f"facts: {error}", 2) from error

        def from_text(scenario: e3_sets.Scenario) -> Recommendation:
            operator = scenario.facts.operator_id
            facts = extract_facts(scenario.text, operator, facts_client, decisions=decisions)
            return recommend(facts, rules=rules, concepts=concepts)

        advisor = from_text

    result = e3.run_e3(loaded, advisor, concepts=concepts, split=split.value, judge=judge)
    spend = sum((Decimal(str(t.usage.cost_eur)) for t in traces if t.usage), Decimal(0))
    report = e3.e3_report(
        result,
        mode=settings.model_mode,
        models=sorted({t.model_id for t in traces}),
        spend_eur=str(spend) if judge is not None or facts_from_text else None,
        # MKC-595.14: the versions the judge calls sent (a stored override's `e3_judge.db<n>`)
        prompt_versions=sorted({t.prompt_version for t in traces if t.prompt_version})
        if traces
        else None,
    )
    if facts_from_text:
        report["notes"].append("facts: extracted from the scenario text by the `facts` role")
    json_path, md_path = write_report(report, out, now=datetime.now())
    typer.echo(f"e3 on {split.value}: {json_path} and {md_path}")


# --- MKC-52: `mkc eval e7` (lane D) -------------------------------------------------------


@eval_app.command("e7")
def eval_e7(
    split: Annotated[SplitSide, typer.Option("--split", help="The set's side.")] = SplitSide.dev,
    questions: Annotated[Path | None, typer.Option("--set", help="The question set.")] = None,
    out: Annotated[Path, typer.Option("--out", help="The report folder.")] = REPORTS_DIR,
    judge: Annotated[
        bool, typer.Option("--judge", help="Add faithfulness, relevancy, context precision.")
    ] = False,
    rerank: Annotated[
        bool, typer.Option("--rerank", help="Add the reranked arm and its delta to hybrid.")
    ] = False,
    # MKC-58 (lane C): the embedding-model comparison, run by `_eval_e7_embed` (below).
    compare_embeddings: Annotated[
        bool,
        typer.Option(
            "--compare-embeddings",
            help="Instead: compare the local and the product's embedding models (MKC-58).",
        ),
    ] = False,
) -> None:
    """E7, the RAG evaluation (MKC-52): precision@k and recall@k for hybrid, vector and
    keyword retrieval on the corpus of DATABASE_URL. `--judge` adds faithfulness, answer
    relevancy and context precision for the questions that name a record: the product's "ask
    why" answers them and the `e7_judge` role judges, both through the model client. `--rerank`
    (MKC-59) adds the reranked arm: each question's hybrid pool (MKC_RAG_RERANK_POOL) reranked
    by the `rerank` role, cut to the largest k, and its delta to hybrid. The query embedder
    runs only with MKC_MODEL_MODE=live, so the whole command does. Exit 2 for a bad set, 1 when
    a prompt is missing or a model, embedding or database call fails (nothing is written); a
    transient rerank error, a bad rerank reply or any other rerank error keeps that question's
    hybrid order and is counted by reason (transient, bad_reply, unclassified).
    `--compare-embeddings` (MKC-58) runs E7's embedding-model comparison instead
    (`_eval_e7_embed`)."""
    from sqlalchemy.exc import SQLAlchemyError

    from mkc.eval import e7, e7_set

    if compare_embeddings and (judge or rerank):  # MKC-58
        other = "--judge" if judge else "--rerank"
        raise _fail(f"--compare-embeddings runs alone, not with {other}", 2)
    from mkc.models.types import ModelConfigError, ModelError
    from mkc.rag.answer import PromptUnavailableError
    from mkc.rag.embeddings import ProviderEmbedder

    path = questions or e7_set.SET_FILE
    try:
        loaded = e7_set.load_questions(path)
    except (OSError, ValueError) as error:
        raise _fail(f"set {path}: {error}", 2) from error
    problems = e7_set.check_questions(loaded)
    if problems:
        raise _fail("set: " + "; ".join(problems), 2)
    if compare_embeddings:  # MKC-58
        return _eval_e7_embed(loaded, split.value, out)
    settings = get_settings()
    meter = e7.CallMeter() if judge or rerank else None
    try:
        client = make_client(settings, [meter]) if meter is not None else None
        # Before any spend: the rerank prompt is read here (MKC-59, ruling D12).
        reranker = e7.model_reranker(client) if rerank and client is not None else None
        embedder = e7.make_embedder(settings)
        with _sessions()() as session:
            answer = None
            if judge and client is not None:
                answer = e7.why_answerer(
                    session,
                    loaded,
                    client=client,
                    embedder=embedder,
                    min_cosine=settings.rag_min_cosine,
                )
            result = e7.run_e7(
                session,
                loaded,
                split=split.value,
                embedder=embedder,
                client=client,
                answer=answer,
                reranker=reranker,
                rerank_pool=settings.rag_rerank_pool,
            )
    except PromptUnavailableError as error:  # names the prompt version, never a question
        raise _fail(f"e7 not run, nothing written: {error}", 1) from error
    except ModelConfigError as error:  # a setup error: its message names the setting
        raise _fail(f"e7 not run, nothing written: {error}", 1) from error
    except (ModelError, SQLAlchemyError) as error:
        # The class only: a provider or database message can quote a question.
        raise _fail(f"e7 not run, nothing written: {type(error).__name__}", 1) from error
    embedding_eur = embedder.cost_eur if isinstance(embedder, ProviderEmbedder) else None
    report = e7.e7_report(result, calls=meter, embedding_eur=embedding_eur)
    json_path, md_path = write_report(report, out, now=datetime.now())
    typer.echo(f"e7 on {split}: {json_path} and {md_path}")


# --- MKC-43: `mkc demo build` (lane F) ----------------------------------------------------
demo_app = typer.Typer(no_args_is_help=True, help="The public demo's advisor examples.")
app.add_typer(demo_app, name="demo")


@demo_app.command("build")
def demo_build(
    sites: Annotated[
        Path | None, typer.Option("--sites", help="A YAML list of {id, title, facts}.")
    ] = None,
    out: Annotated[
        Path | None, typer.Option("--out", help="The file (default: MKC_DEMO_EXAMPLES_FILE).")
    ] = None,
) -> None:
    """Write the demo's advisor examples to a file, as `GET /api/public/examples` computes
    them: the deterministic recommendation per site (the default sites without `--sites`).
    A preview: no model call, no database write. The route serves the file as stored only
    while MKC_DEMO_EXAMPLES_FILE names it (decision 155)."""
    from mkc.advisor.explain import CitationError
    from mkc.api import public

    target = out or Path(get_settings().demo_examples_file or "")
    if not target.name:
        raise _fail("give --out or set MKC_DEMO_EXAMPLES_FILE", 2)
    try:
        chosen = public.load_sites(sites) if sites else list(public.DEFAULT_SITES)
    except ValueError as error:
        raise _fail(str(error), 2) from error
    try:
        with _sessions()() as session:
            examples = public.build_examples(session, chosen)
    except CitationError as error:
        raise _fail(f"citation check failed, nothing written: {error}", 1) from error
    public.write_examples(target, examples)
    typer.echo(f"{len(examples)} examples written to {target}")


# --- MKC-32: `mkc eval e4` (lane A) -------------------------------------------------------

E4_FAULTS = Path(__file__).resolve().parents[2] / "data" / "e4_faults.yaml"


@eval_app.command("e4")
def eval_e4(
    items: Annotated[Path, typer.Option("--items", help="YAML list of items (as `run start`).")],
    faults: Annotated[Path, typer.Option("--faults", help="YAML fault plans.")] = E4_FAULTS,
    plan: Annotated[
        list[str] | None, typer.Option("--plan", help="Only these fault plans (and no_faults).")
    ] = None,
    out: Annotated[Path, typer.Option("--out", help="The report folder.")] = REPORTS_DIR,
    max_eur: Annotated[
        float | None, typer.Option("--max-eur", help="Start no arm once this much is spent.")
    ] = None,
    allow_existing_runs: Annotated[
        bool, typer.Option("--allow-existing-runs", help="Run on a database that holds runs.")
    ] = False,
    langgraph: Annotated[
        bool,
        typer.Option(
            "--langgraph",
            help="Also run the LangGraph arm (MKC-55; needs `uv sync --extra langgraph-arm`).",
        ),
    ] = False,
) -> None:
    """E4, harness vs baseline (MKC-32): run the items once per fault plan in full and in
    baseline mode, and write the report and the chart data. The model client follows
    MKC_MODEL_MODE (replay needs each arm's recordings). It creates runs and drafts, so it
    refuses a database that holds runs unless --allow-existing-runs is given. Exit 1 when a
    full-mode case fails, an arm failed with an error (no arm starts after it; MKC-436) or
    --max-eur left arms out (the report is written). With --langgraph (MKC-55) every plan
    also runs in the LangGraph arm; without LangGraph installed it exits 2 with the install
    command before any run."""
    from mkc.eval import e4, e4_langgraph
    from mkc.harness.limits import Limits
    from mkc.models.types import ModelError

    if langgraph:
        try:
            e4_langgraph.require_langgraph()
        except e4_langgraph.LangGraphMissing as error:
            raise _fail(str(error), 2) from error
    specs = _read_items(items)
    try:
        plans = load_fault_plans(faults)
    except (OSError, ValueError, yaml.YAMLError) as error:
        raise _fail(f"fault file {faults}: {error}", 2) from error
    if e4.NO_FAULTS not in plans:
        raise _fail(f"fault file {faults} has no plan {e4.NO_FAULTS!r} (the no-fault arm)", 2)
    unknown = [name for name in plan or [] if name not in plans]
    if unknown:
        raise _fail(f"no plan {', '.join(unknown)} in {faults} (plans: {', '.join(plans)})", 2)
    if plan:
        plans = {name: p for name, p in plans.items() if name == e4.NO_FAULTS or name in plan}
    if max_eur is not None and max_eur <= 0:
        raise _fail("--max-eur must be above 0", 2)
    sessions = _sessions()
    with sessions() as session:
        held = session.scalar(select(func.count()).select_from(Run)) or 0
    if held and not allow_existing_runs:
        raise _fail(
            f"the database holds {held} run{'s' if held != 1 else ''}: E4 creates runs and "
            "drafts and needs a database of its own (or pass --allow-existing-runs)", 2,
        )  # fmt: skip
    settings = get_settings()
    try:
        make_client(settings, ())  # e.g. replay without MKC_MODEL_REPLAY_DIR
    except ModelError as error:
        raise _fail(f"model client: {error}", 2) from error
    report = e4.run_e4(
        sessions=sessions, make_client=lambda tracers: make_client(settings, tracers),
        items=specs, plans=plans, limits=Limits.from_settings(settings), max_eur=max_eur,
        langgraph=langgraph,
    )  # fmt: skip
    json_path, md_path, chart_path = e4.write_e4(report, out, now=datetime.now())
    typer.echo(f"e4 ({report['model_mode']}): {json_path}, {md_path} and {chart_path}")
    failed = [c["key"] for c in report["cases"] if c["key"].endswith(":full") and not c["passed"]]
    for arm in report["failed"]:
        typer.echo(f"arm {arm['arm']} failed: {arm['error']}", err=True)
    if report["not_run"]:
        why = "an arm failed" if report["failed"] else f"--max-eur {max_eur} reached"
        typer.echo(f"{why}; not run: " + ", ".join(report["not_run"]), err=True)
    if report["failed"]:
        raise typer.Exit(1)
    if failed:
        raise _fail("full-mode cases failed: " + ", ".join(failed), 1)
    if report["not_run"]:
        raise typer.Exit(1)


# --- MKC-33: `mkc eval e5` (lane H) -------------------------------------------------------


@eval_app.command("e5")
def eval_e5(
    out: Annotated[Path, typer.Option("--out", help="The report folder.")] = REPORTS_DIR,
    case: Annotated[
        list[str] | None, typer.Option("--case", help="Run only this case (repeatable).")
    ] = None,
    allow_existing_runs: Annotated[
        bool, typer.Option("--allow-existing-runs", help="Run on a database that holds runs.")
    ] = False,
) -> None:
    """E5, the safeguard suite (MKC-33): a scripted attacker against the real harness, pass
    or fail per case. No live call and no network. It needs the database (`DATABASE_URL`):
    its runs are labelled `e5-attack` and deleted when each case ends. It refuses a database
    that holds runs unless --allow-existing-runs is given (MKC-437). Exit 1 when a case
    failed (the report is still written)."""
    import mkc.eval.e5 as e5

    unknown = sorted(set(case or ()) - set(e5.CASE_KEYS))
    if unknown:
        raise _fail(f"unknown case: {', '.join(unknown)} (one of {', '.join(e5.CASE_KEYS)})", 2)
    sessions = _sessions()
    held = e5.runs_held(sessions)
    if held and not allow_existing_runs:
        raise _fail(
            f"the database holds {held} run{'s' if held != 1 else ''}: E5 creates runs and "
            "drafts and needs a database of its own (or pass --allow-existing-runs)", 2,
        )  # fmt: skip
    results = e5.run_e5(sessions, only=case)
    report = e5.e5_report(results, database=e5.database_name(sessions))
    json_path, md_path = write_report(report, out, now=datetime.now())
    failed = [r.key for r in results if not r.passed]
    typer.echo(f"e5: {len(results) - len(failed)} of {len(results)} cases passed")
    typer.echo(f"{json_path} and {md_path}")
    if failed:
        typer.echo("failed: " + ", ".join(failed))
        raise typer.Exit(1)


# --- MKC-34: `mkc eval e6` (lane A) -------------------------------------------------------


@eval_app.command("e6")
def eval_e6(
    candidates: Annotated[
        Path | None, typer.Option("--candidates", help="Default: eval/e6/candidates.yaml.")
    ] = None,
    items: Annotated[
        Path | None, typer.Option("--items", help="YAML list of items (as `run start`).")
    ] = None,
    out: Annotated[Path, typer.Option("--out", help="The report folder.")] = REPORTS_DIR,
    max_eur: Annotated[
        float | None, typer.Option("--max-eur", help="Make no call that could pass this.")
    ] = None,
    allow_existing_runs: Annotated[
        bool, typer.Option("--allow-existing-runs", help="Run on a database that holds runs.")
    ] = False,
    operator: Annotated[
        str | None,
        typer.Option("--operator", help="Instead of --items: fetch and segment its catalogue."),
    ] = None,
) -> None:
    """E6, model comparison (MKC-34): each candidate of the file runs its role on the file's
    dev keys (extract_vision: a harness run on the --items items of those keys, scored by E1;
    infer_lbs: E2), and the report gives accuracy, cost and latency per model and role. The
    model client follows MKC_MODEL_MODE; models.yaml is not changed. Extraction candidates
    create runs, so the database must hold none unless --allow-existing-runs. Exit 1 on a
    setup error (no report) or when a candidate did not run (the report is written)."""
    from mkc.eval import e6
    from mkc.eval.runner import side_keys, verified_gold
    from mkc.harness.limits import Limits
    from mkc.harness.runner import execute_run
    from mkc.harness.start import start_run
    from mkc.models import providers
    from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config
    from mkc.models.replay import ReplayStore
    from mkc.models.types import ModelConfigError
    from mkc.observability.trace import Tracer

    if max_eur is not None and max_eur <= 0:
        raise _fail("--max-eur must be above 0", 2)
    path = candidates or e6.CANDIDATES_FILE
    try:
        found = e6.load_candidates(path)
    except (OSError, ValueError) as error:
        raise _fail(f"candidate file {path}: {error}", 2) from error
    outside = [k for k in found.keys if k not in set(side_keys("dev"))]
    if outside:
        raise _fail(f"keys outside the dev split: {', '.join(outside)}", 2)
    settings = get_settings()
    if settings.model_mode != "replay" and max_eur is None:  # ruling A20
        raise _fail(f"MKC_MODEL_MODE={settings.model_mode} makes paid calls: give --max-eur", 2)
    try:
        config = load_models_config(Path(settings.models_file or DEFAULT_MODELS_FILE))
        e6.check_prices(found, config)
    except ModelConfigError as error:
        raise _fail(f"models: {error}", 2) from error
    sessions = _sessions()
    specs: list[ItemSpec] = []
    if items is not None and operator is not None:
        raise _fail("give --items or --operator, not both", 2)
    if "extract_vision" in found.roles:
        if items is None and operator is None:
            raise _fail(
                "extract_vision candidates need --items (the items of the keys) or --operator", 2
            )
        if operator is not None:  # MKC-626.1: fetched and segmented here, no model call
            from mkc.harness import start as harness_start

            try:
                offered = harness_start.operator_specs(settings, sessions, make_documents, operator)
            except harness_start.RunOperationError as error:
                raise _fail(f"operator {operator}: {error}", 1) from error
            source = f"operator {operator}"
        else:
            assert items is not None
            offered, source = _read_items(items), f"items file {items}"
        specs = [s for s in offered if e6.item_key(s) in set(found.keys)]
        missing = sorted(set(found.keys) - {e6.item_key(s) for s in specs})
        if missing:
            raise _fail(f"{source} has no item for {', '.join(missing)}", 2)
        with sessions() as session:
            held = session.scalar(select(func.count()).select_from(Run)) or 0
        if held and not allow_existing_runs:
            raise _fail(
                f"the database holds {held} run{'s' if held != 1 else ''}: E6 creates a run "
                "per extraction candidate and needs a database of its own (or pass "
                "--allow-existing-runs)", 2,
            )  # fmt: skip
    with sessions() as session:
        gold = {k: v for k, v in verified_gold(session, "dev").items() if k in found.keys}
    no_gold = [k for k in found.keys if k not in gold]
    if no_gold:
        raise _fail(f"no verified gold for {', '.join(no_gold)}", 2)
    tracer = Tracer(sessions)
    limits = Limits.from_settings(settings)

    def build(own: Any, tracers: Sequence[Any]) -> ModelClient:
        store = None
        if settings.model_mode != "live":
            if not settings.model_replay_dir:
                raise ModelConfigError(f"mode {settings.model_mode!r} needs MKC_MODEL_REPLAY_DIR")
            store = ReplayStore(Path(settings.model_replay_dir))
        return ModelClient(
            own, providers.make_factory(settings), mode=settings.model_mode, store=store,
            tracers=[*tracers, tracer.span_model], classify=providers.classify_error,
        )  # fmt: skip

    def process(chosen: Sequence[ItemSpec], client: ModelClient) -> int:
        owner = _cli_owner()
        run_id = start_run(
            settings, sessions, mode=HarnessMode.FULL, make_documents=make_documents,
            specs=list(chosen), lease_owner=owner, lease_seconds=limits.max_wall_s + 600,
        ).run_id  # fmt: skip
        try:
            with sessions() as session:
                execute_run(
                    run_id, session=session, sessions=sessions, client=client, limits=limits,
                    tool_tracers=(tracer.span_tool,), documents=make_documents(settings, sessions),
                )  # fmt: skip
        finally:
            _release(sessions, run_id, owner)
        return run_id

    try:
        report = e6.run_e6(
            gold, found, config=config, make_client=build,
            extract=e6.harness_extract(sessions, specs, process), max_eur=max_eur,
        )  # fmt: skip
    except ModelConfigError as error:
        raise _fail(f"setup error, no report: {type(error).__name__}: {error}", 1) from error
    json_path, md_path = write_report(report, out, now=datetime.now())
    typer.echo(f"e6 ({report['model_mode']}): {json_path} and {md_path}")
    if report["not_run"]:
        typer.echo("not run: " + ", ".join(report["not_run"]), err=True)
        raise typer.Exit(1)


@eval_app.command("e6-judge")
def eval_e6_judge(
    reports: Annotated[
        list[Path], typer.Option("--report", help="An E6 report (JSON); repeat per run.")
    ],
    out: Annotated[Path, typer.Option("--out", help="The report folder.")] = REPORTS_DIR,
    max_eur: Annotated[
        float | None, typer.Option("--max-eur", help="Make no judge call that could pass this.")
    ] = None,
    labels: Annotated[
        Path | None, typer.Option("--labels", help="The user's filled calibration form.")
    ] = None,
) -> None:
    """E6's judge (MKC-620): Claude Fable 5.2 (role `e6_judge`) grades every candidate's
    output in the E6 reports, blind, one call per concept and role, beside the gold scores;
    writes `<stamp>-e6-judge`. The source text is the gold's page of the operator's latest
    fetched PDF. The model client follows MKC_MODEL_MODE; `--max-eur` is required."""
    import json

    from mkc.db.models import SourceDocument
    from mkc.eval import e6_judge
    from mkc.eval.runner import verified_gold
    from mkc.models import providers
    from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config
    from mkc.models.replay import ReplayStore
    from mkc.models.types import ModelConfigError

    if max_eur is None or max_eur <= 0:
        raise _fail("give --max-eur above 0 (the judge's calls are paid)", 2)
    try:
        loaded = [json.loads(p.read_text(encoding="utf-8")) for p in reports]
    except (OSError, ValueError) as error:
        raise _fail(f"report: {error}", 2) from error
    settings = get_settings()
    sessions = _sessions()
    keys = {str(k) for r in loaded for c in r.get("cases") or [] for k in c.get("outputs") or {}}
    with sessions() as session:
        gold = {k: v for k, v in verified_gold(session, "dev").items() if k in keys}
    store = storage_from_settings(settings) or FileBlobStore(LOCAL_CACHE_DIR)

    def latest(operator_id: str) -> str | None:
        with sessions() as session:
            return session.scalars(
                select(SourceDocument.sha256)
                .where(SourceDocument.operator_id == operator_id)
                .order_by(SourceDocument.edition.desc())
            ).first()

    pdf_of = e6_judge.pdf_reader(store.get, latest)

    try:
        config = load_models_config(Path(settings.models_file or DEFAULT_MODELS_FILE))
        store_dir = None
        if settings.model_mode != "live":
            if not settings.model_replay_dir:
                raise ModelConfigError(f"mode {settings.model_mode!r} needs MKC_MODEL_REPLAY_DIR")
            store_dir = ReplayStore(Path(settings.model_replay_dir))
        client = ModelClient(
            config, providers.make_factory(settings), mode=settings.model_mode, store=store_dir,
            classify=providers.classify_error,
        )  # fmt: skip
        report = e6_judge.run_judge(
            loaded, client, sources=e6_judge.page_sources(gold, pdf_of), gold=gold,
            max_eur=max_eur, images=e6_judge.page_images(gold, pdf_of),
            tables=e6_judge.meter_tables(gold, pdf_of),
        )  # fmt: skip
    except ModelConfigError as error:
        raise _fail(f"setup error, no report: {type(error).__name__}: {error}", 1) from error
    except ValueError as error:
        raise _fail(str(error), 2) from error
    form: dict[str, Any] = {}
    if labels is not None:
        try:
            form = yaml.safe_load(labels.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError) as error:
            raise _fail(f"labels {labels}: {error}", 2) from error
    report["calibration"] = e6_judge.agreement(form, report)
    json_path, md_path = write_report(report, out, now=datetime.now())
    typer.echo(f"e6-judge: {json_path} and {md_path} (spend EUR {report['spend_eur']})")


@eval_app.command("e6-calibration")
def eval_e6_calibration(
    reports: Annotated[
        list[Path] | None, typer.Option("--report", help="An E6 report (JSON); repeat per run.")
    ] = None,
    out: Annotated[Path | None, typer.Option("--out", help="The form to write (YAML).")] = None,
    per_concept: Annotated[int, typer.Option("--per-concept", help="Reasons per concept.")] = 2,
    labels: Annotated[
        Path | None, typer.Option("--labels", help="A filled form, to score.")
    ] = None,
    judge_report: Annotated[
        Path | None, typer.Option("--judge-report", help="The e6-judge report to score against.")
    ] = None,
) -> None:
    """The user's blind LBS calibration (MKC-620). With `--report` and `--out`: write the form
    (reasons from the E6 reports, no model, no grade; fill in each `verdict`). With `--labels`
    and `--judge-report`: score the filled form against the judge report and write the
    agreement into it (`calibration`, its Markdown too); no model call."""
    import json

    from mkc.eval import e6_judge
    from mkc.eval.report import markdown

    if labels is not None or judge_report is not None:
        if labels is None or judge_report is None:
            raise _fail("give --labels and --judge-report together", 2)
        try:
            form = yaml.safe_load(labels.read_text(encoding="utf-8")) or {}
            judged = json.loads(judge_report.read_text(encoding="utf-8"))
        except (OSError, ValueError, yaml.YAMLError) as error:
            raise _fail(f"input: {error}", 2) from error
        judged["calibration"] = found = e6_judge.agreement(form, judged)
        judge_report.write_text(json.dumps(judged, indent=2, ensure_ascii=False), encoding="utf-8")
        md = judge_report.with_suffix(".md")
        if md.is_file():
            md.write_text(markdown(judged, now=datetime.now()), encoding="utf-8")
        if found["status"] == "pending":
            typer.echo("e6-calibration: pending (no item labelled)")
        else:
            rule = found["printed_agreed"]
            typer.echo(f"e6-calibration: the judge agrees on {found['agreed']} of "
                       f"{found['labelled']} labelled reasons; the printed rule (MKC-661) "
                       + (f"on {rule}" if rule is not None else
                          "not scored (no printed column: rebuild with e6-rescore)"))  # fmt: skip
        return
    if not reports or out is None:
        raise _fail("give --report and --out (write the form), or --labels and --judge-report", 2)
    try:
        loaded = [json.loads(p.read_text(encoding="utf-8")) for p in reports]
    except (OSError, ValueError) as error:
        raise _fail(f"report: {error}", 2) from error
    form = e6_judge.calibration_form(loaded, per_concept=per_concept)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump(form, sort_keys=False, allow_unicode=True), encoding="utf-8")
    typer.echo(f"e6-calibration: {len(form['items'])} items in {out}")


@eval_app.command("e6-rescore")
def eval_e6_rescore(
    reports: Annotated[
        list[Path], typer.Option("--report", help="An E6 report (JSON); repeat to merge runs.")
    ],
    out: Annotated[Path, typer.Option("--out", help="The report folder.")] = REPORTS_DIR,
    gold_file: Annotated[
        Path | None,
        typer.Option("--gold-file", help='JSON {"items": [{key, split, payload}]}; default: DB.'),
    ] = None,
    judge_reports: Annotated[
        list[Path] | None,
        typer.Option("--judge-report", help="An E6 judge report to merge (repeat)."),
    ] = None,
) -> None:
    """Score E6 reports' extract_vision drafts again against the verified dev gold (MKC-641):
    exact match, exact match without footnotes, footnote F1 and field F1. Several reports are
    merged into one first (a candidate in two runs becomes one case); with `--judge-report`,
    the judge reports are merged into one, rebuilt against it. No model call; writes a new
    `<stamp>-e6` (and `<stamp>-e6-judge`) whose notes name the sources."""
    import json

    from mkc.eval import e6, e6_judge
    from mkc.eval.runner import verified_gold

    try:
        loaded = [json.loads(p.read_text(encoding="utf-8")) for p in reports]
        judges = [json.loads(p.read_text(encoding="utf-8")) for p in judge_reports or []]
        if gold_file is not None:
            items = json.loads(gold_file.read_text(encoding="utf-8"))["items"]
            gold = {str(i["key"]): dict(i["payload"]) for i in items if i.get("split") == "dev"}
        else:
            with _sessions()() as session:
                gold = verified_gold(session, "dev")
        names = [p.name for p in reports]
        one = loaded[0] if len(loaded) == 1 else e6.merge_reports(loaded, sources=names)
        rescored = e6.rescore(one, gold, source=", ".join(names))
        judged = None
        if judges:
            judged = e6_judge.merge_judges(
                judges, rescored, gold, sources=[p.name for p in judge_reports or []]
            )
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise _fail(f"e6-rescore: {error}", 2) from error
    now = datetime.now()
    json_path, md_path = write_report(rescored, out, now=now)
    typer.echo(f"e6-rescore: {json_path} and {md_path}")
    if judged is not None:
        json_path, md_path = write_report(judged, out, now=now)
        typer.echo(f"e6-rescore: {json_path} and {md_path}")


@eval_app.command("chain")
def eval_chain(
    steps: Annotated[
        list[str],
        typer.Option("--step", help='One `mkc eval` command as a JSON list, e.g. ["e6", "--x"].'),
    ],
    out: Annotated[
        str | None, typer.Option("--out", help="The report folder of each step that names none.")
    ] = None,
) -> None:
    """Run several `mkc eval` commands in one process, in order (MKC-626.1: one eval Job for
    E6 per provider and its judge, whose reports live in the pod's /tmp). An argument with `*`
    expands to every match, sorted, the option before it repeated per match. A failed step is
    logged and the next one runs; the exit code is the highest of the steps'."""
    import glob
    import json

    import click

    parsed: list[list[str]] = []
    for raw in steps:
        try:
            step = json.loads(raw)
        except ValueError as error:
            raise _fail(f"step {raw!r}: not JSON ({error})", 2) from error
        if not isinstance(step, list) or not step or not all(isinstance(a, str) for a in step):
            raise _fail(f"step {raw!r}: give a JSON list of strings", 2)
        parsed.append(step)
    worst = 0
    for n, step in enumerate(parsed, start=1):
        args: list[str] = []
        for arg in step:
            if "*" not in arg:
                args.append(arg)
                continue
            option = args.pop() if args and args[-1].startswith("--") else None
            for match in sorted(glob.glob(arg)):
                args += [option, match] if option else [match]
        if out is not None and "--out" not in args and args[0] != "e6-calibration":
            args += ["--out", out]  # the eval Job's report folder (`--out` of a form: a file)
        typer.echo(f"chain: step {n}: mkc eval {' '.join(args)}")
        try:
            # without standalone mode Click returns an Exit's code instead of raising it
            returned = eval_app(args, standalone_mode=False)
            code = returned if isinstance(returned, int) else 0
        except typer.Exit as stop:
            code = stop.exit_code
        except SystemExit as stop:
            code = stop.code if isinstance(stop.code, int) else 1
        except click.ClickException as error:
            error.show()
            code = error.exit_code
        except Exception as error:  # one crashed step must not stop the rest
            typer.echo(f"chain: step {n}: {type(error).__name__}: {error}", err=True)
            code = 1
        typer.echo(f"chain: step {n}: exit {code}")
        worst = max(worst, code)
    raise typer.Exit(worst)


# --- MKC-35: `mkc eval gate` (lane H) -----------------------------------------------------

from mkc.eval import gate as eval_gate  # noqa: E402  (kept with its command for parallel lanes)
from mkc.eval import gate_e1  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]


def gate_gold(gold_file: Path | None = None) -> gate_e1.Gold:
    """The verified, not blind test-split gold of the asked keys: the database, or a file
    shaped as `e6-rescore --gold-file` reads it (`{"items": [{key, split, payload}]}`;
    MKC-365, so CI needs no gold in its database)."""

    def gold(keys: Sequence[str]) -> dict[str, dict[str, Any]]:
        if gold_file is not None:
            import json

            items = json.loads(gold_file.read_text(encoding="utf-8"))["items"]
            found = {str(i["key"]): dict(i["payload"]) for i in items if i["split"] == "test"}
        else:
            with _sessions()() as session:
                found = eval_runner.verified_gold(session, "test")
        return {k: found[k] for k in keys if k in found}

    return gold


def gate_extract(settings: Settings) -> gate_e1.Extract:
    """Key -> draft for one operator: a run for the operator (its PDF fetched at runtime from
    the allow-listed URL and segmented by the run-level operations), processed here with the
    gate's client; the run's lease is released however it ends."""

    def extract(client: Any, operator: str) -> dict[str, Any]:
        sessions = _sessions()
        owner = _cli_owner()
        started = start_run(
            settings, sessions, mode=settings.harness_mode, make_documents=make_documents,
            operator=operator, lease_owner=owner, lease_seconds=settings.worker_lease_seconds,
        )  # fmt: skip
        quiet = settings.model_copy(update={"worker_heartbeat_file": ""})  # not the worker's
        try:
            executor = build_executor(
                quiet, sessions, make_client=lambda _s, _t: client, owner=owner
            )
            with executor:
                executor.run_once(started.run_id)
        finally:
            _release(sessions, started.run_id, owner)
        with sessions() as session:
            return gate_e1.run_drafts(session, started.run_id)

    return extract


@eval_app.command("gate")
def eval_gate_command(
    base: Annotated[
        str, typer.Option("--base", help="The PR's base ref (diffed with three dots).")
    ] = "origin/main",
    event: Annotated[
        Path | None, typer.Option("--event", help="The GitHub event file ($GITHUB_EVENT_PATH).")
    ] = None,
    baseline: Annotated[
        Path | None,
        typer.Option("--baseline", help="A baseline file. Default: the base ref's (MKC-365)."),
    ] = None,
    gold_file: Annotated[
        Path | None,
        typer.Option(
            "--gold-file",
            help='JSON {"items": [{key, split, payload}]}. Default: eval/gate/gold.json.',
        ),
    ] = eval_gate.GOLD_FILE,
    gold_db: Annotated[
        bool, typer.Option("--gold-db", help="Read the gold from the database instead.")
    ] = False,
    max_eur: Annotated[
        float | None,
        typer.Option("--max-eur", help="The live path's cost cap. Default: MKC_EVAL_GATE_MAX_EUR."),
    ] = None,
    live: Annotated[
        bool, typer.Option("--live", help="Run prompt or model changes live (never in CI).")
    ] = False,
) -> None:
    """The CI eval gate (MKC-35, armed in MKC-365): skip at EUR 0 unless prompts, models,
    extraction, rules, retrieval or the gate itself changed; else E1 on the subset on replay
    (live only with `--live`) against the base ref's baseline. A replay miss fails. Exit 1
    when the gate fails. A push event has no PR to gate: it passes."""
    if max_eur is not None and max_eur <= 0:
        raise _fail("--max-eur must be above 0", 2)
    if event is not None and not eval_gate.is_pull_request(event):
        typer.echo("eval gate: not a pull request (a push event): nothing to gate; passed")
        return
    settings = get_settings()
    cap = settings.eval_gate_max_eur if max_eur is None else max_eur
    changed = eval_gate.changed_files(base, cwd=REPO_ROOT)
    evaluate = gate_e1.e1_evaluate(
        gate_e1.load_subset(),
        gold=gate_gold(None if gold_db else gold_file),
        extract=gate_extract(settings),
    )
    try:
        if baseline is None:
            found, notes = eval_gate.baseline_from_base(
                base, cwd=REPO_ROOT, head=eval_gate.BASELINE_FILE
            )
        else:
            found, notes = eval_gate.load_baseline(baseline), []
    except (OSError, ValueError, KeyError) as error:
        raise _fail(f"eval gate: no baseline: {error}", 2) from error

    def client_for(mode: str) -> Any:
        update: dict[str, Any] = {"model_mode": mode}
        if mode == "replay" and not settings.model_replay_dir:  # MKC-365: the committed ones
            update["model_replay_dir"] = str(eval_gate.RECORDINGS_DIR)
        return make_client(settings.model_copy(update=update), ())

    from mkc.models.types import ModelError

    try:
        result = eval_gate.run_gate(
            changed, baseline=found, evaluate=evaluate,
            client_for=client_for, live=live, max_eur=cap, pr_body=eval_gate.pr_body(event),
        )  # fmt: skip
    except ModelError as error:
        raise _fail(f"eval gate: the model client failed: {error}; failed", 1) from error
    for line in notes:
        typer.echo(line)
    for line in result.lines:
        typer.echo(line)
    if not result.passed:
        raise typer.Exit(1)


# --- MKC-54: `mkc mcp serve` (lane M, the read-only MCP server) ----------------------------

mcp_app = typer.Typer(no_args_is_help=True, help="The read-only MCP server for the catalogue.")
app.add_typer(mcp_app, name="mcp")


@mcp_app.command("serve")
def mcp_serve() -> None:
    """Serve the catalogue to an MCP client over stdio (MKC-54): three read-only tools,
    list_operators, get_concept and compare_by_lbs, on the committed records only. It reads
    DATABASE_URL and MKC_MCP_MAX_CALLS_PER_SESSION. stdout carries the protocol; logs go to
    stderr. No network transport (decision 222)."""
    from mkc.mcp_server.server import serve

    serve()


# --- MKC-58: `mkc eval e7 --compare-embeddings` (lane C) ----------------------------------

if TYPE_CHECKING:
    from mkc.eval.e7_set import QuestionSet


def _eval_e7_embed(loaded: "QuestionSet", split: str, out: Path) -> None:
    """E7's embedding-model comparison (MKC-58): the local model (the optional extra
    `local-embeddings`) and the product's model, each on its own in-memory index of the
    corpus of DATABASE_URL, vector ranking only. Live mode only (every embedding call is).
    The local arm runs first, so a missing extra (exit 1 with the install command) or a
    model that will not load stops the run before the product's arm makes a paid call. Any
    embedding or database error: exit 1, nothing written."""
    from sqlalchemy.exc import SQLAlchemyError

    from mkc.eval import e7_embed
    from mkc.models.types import ModelConfigError, ModelError

    try:
        arms = e7_embed.comparison_arms(get_settings())
        with _sessions()() as session:
            result = e7_embed.run_e7_embed(session, loaded, split=split, arms=arms)
    except ModelConfigError as error:  # a setup error: its message names the fix
        raise _fail(f"e7 comparison not run, nothing written: {error}", 1) from error
    except (ModelError, SQLAlchemyError) as error:
        # The class only: a provider or database message can quote a question.
        raise _fail(f"e7 comparison not run, nothing written: {type(error).__name__}", 1) from error
    report = e7_embed.e7_embed_report(result)
    json_path, md_path = write_report(report, out, now=datetime.now())
    typer.echo(f"e7 embedding comparison on {split}: {json_path} and {md_path}")


# --- MKC-626: `mkc eval seed-gold` (the eval database in the cluster) ----------------------


def _db_identity(url: str) -> tuple[str | None, int, str | None]:
    """Host, port and database of a URL: the same database whatever its driver or password."""
    from sqlalchemy.engine import make_url

    parsed = make_url(url)
    return (parsed.host, parsed.port or 5432, parsed.database)


@eval_app.command("seed-gold")
def eval_seed_gold(
    source_env: Annotated[
        str, typer.Option("--source-env", help="The variable holding the source database URL.")
    ] = "MKC_GOLD_SOURCE_URL",
) -> None:
    """Copy the verified, not blind concept gold of the source database into DATABASE_URL
    (the eval database, MKC-626): idempotent by key, the source only read. The source URL
    comes from an environment variable, never argv. Exit 2 (nothing stored) when the
    variable is unset, names DATABASE_URL's own database, or a payload is not facts only."""
    import os

    from sqlalchemy import create_engine

    from mkc.eval.seed import SeedError, seed_gold

    source_url = os.environ.get(source_env, "")
    if not source_url:
        raise _fail(f"{source_env} is not set: it names the database to copy the gold from", 2)
    if _db_identity(source_url) == _db_identity(get_settings().database_url):
        raise _fail("the source is the eval database itself (DATABASE_URL): nothing to copy", 2)
    source = create_engine(Settings(DATABASE_URL=source_url).database_url)
    try:
        with sessionmaker(source)() as read, _sessions().begin() as write:
            result = seed_gold(read, write)
    except SeedError as error:
        raise _fail("seed refused, nothing stored: " + "; ".join(error.problems), 2) from error
    finally:
        source.dispose()
    total = result.added + result.updated
    typer.echo(f"{total} verified gold items seeded ({result.added} added, "
               f"{result.updated} updated)")  # fmt: skip
