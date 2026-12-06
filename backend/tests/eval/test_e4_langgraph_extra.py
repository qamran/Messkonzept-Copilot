"""MKC-55 (ruling A-55-2; rulings A-55-3 and A-55-4 where no package is needed): `langgraph`
is an optional extra (`langgraph-arm`) that no default install carries; the arm's import is
lazy and names the install command. Tier A: runs with or without the package (see
`tests.eval.langgraph_arm`). Where the package must be missing, the test hides it
(`sys.modules["langgraph"] = None`), so it holds on a PC that has the extra too.

Guards (green today, kept green): no default install carries LangGraph; no `uv sync` line
of the image, CI or the gate names an extra; the default E4 report has two arms; the product
path never imports the arm.
"""

import ast
import re
import subprocess
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.db.models import Run
from mkc.harness.limits import Limits
from tests.eval.langgraph_arm import EXTRA, INSTALL
from tests.models.guards import PROVIDER_MODULES, default_install, forbidden_locked_packages

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent
SRC = BACKEND / "src"
ARM = "mkc/eval/e4_langgraph"
"""The arm: `mkc/eval/e4_langgraph.py`, or a package of that name."""


def _pyproject() -> dict[str, Any]:
    return tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))


def _lock() -> dict[str, Any]:
    return tomllib.loads((BACKEND / "uv.lock").read_text(encoding="utf-8"))


def _arm_sources() -> list[Path]:
    return [p for p in sorted(SRC.rglob("*.py")) if p.relative_to(SRC).as_posix().startswith(ARM)]


@pytest.fixture
def no_langgraph(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """`import langgraph` fails as on an install without the extra."""
    for name in [n for n in sys.modules if n == "langgraph" or n.startswith("langgraph.")]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, "langgraph", None)
    yield


# --- the optional extra ---------------------------------------------------------------------


def test_the_extra_pins_langgraph() -> None:
    extras = _pyproject()["project"].get("optional-dependencies", {})
    assert EXTRA in extras, f"no [project.optional-dependencies] {EXTRA!r}"
    pins = [r for r in extras[EXTRA] if re.match(r"\s*langgraph\b(?![-_.])", r)]
    assert len(pins) == 1, extras[EXTRA]
    assert re.fullmatch(r"langgraph==\d+(\.\d+)+", pins[0].replace(" ", "")), pins[0]


def test_the_lock_resolves_langgraph_for_the_extra_only() -> None:
    (mkc,) = [p for p in _lock()["package"] if p["name"] == "mkc"]
    extra = {d["name"] for d in mkc.get("optional-dependencies", {}).get(EXTRA, [])}
    assert "langgraph" in extra
    assert "langgraph" not in {d["name"] for d in mkc["dependencies"]}


def test_no_default_install_carries_langgraph() -> None:
    """The image (`uv sync --no-dev`) and CI (`uv sync --locked`, every group) resolve no
    LangGraph package and not the `langchain` meta-package (guard)."""
    for groups in (False, True):
        names = default_install(_lock(), groups=groups)
        assert "langchain-core" in names  # the walk reaches the real dependencies
        assert forbidden_locked_packages("".join(f'name = "{n}"\n' for n in names)) == []


def _sync_lines(path: Path) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").splitlines() if "uv sync" in line]


def test_the_image_ci_and_gate_install_no_extra() -> None:
    files = [BACKEND / "Dockerfile", ROOT / ".github" / "workflows" / "ci.yml",
             ROOT / "scripts" / "pre_pr.sh"]  # fmt: skip
    lines = [(path.name, line) for path in files for line in _sync_lines(path)]
    assert lines, "no `uv sync` line found"
    for name, line in lines:
        assert "--extra" not in line and "--all-extras" not in line, f"{name}: {line.strip()}"


# --- lazy import and the install hint -------------------------------------------------------


def test_importing_the_cli_e4_and_the_arm_imports_no_langgraph() -> None:
    """In a fresh interpreter with `langgraph` hidden, the CLI, E4 and the arm import."""
    code = (
        "import sys\n"
        "sys.modules['langgraph'] = None\n"
        "import mkc.cli, mkc.eval.e4, mkc.eval.e4_langgraph\n"
        "print('ok', sorted(n for n in sys.modules if n.startswith('langgraph.')))\n"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, capture_output=True,
                          text=True, timeout=120, check=False)  # fmt: skip
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.strip() == "ok []"


def test_without_the_package_the_arm_names_the_install_command(no_langgraph: None) -> None:
    from mkc.eval.e4_langgraph import EXTRA as ARM_EXTRA
    from mkc.eval.e4_langgraph import INSTALL_HINT, LangGraphMissing, require_langgraph

    assert ARM_EXTRA == EXTRA
    assert INSTALL in INSTALL_HINT
    assert issubclass(LangGraphMissing, Exception)
    with pytest.raises(LangGraphMissing, match=re.escape(INSTALL)):
        require_langgraph()


def test_without_the_package_run_e4_refuses_the_arm_before_any_run(
    no_langgraph: None, engine: Engine, sessions: sessionmaker[Session]
) -> None:
    from mkc.eval.e4 import run_e4
    from mkc.eval.e4_langgraph import LangGraphMissing
    from mkc.harness.faults import load_fault_plans
    from tests.eval.test_e4_runner import E4_FILE, LIMITS, items, make_client_factory

    _, make_client = make_client_factory()
    with pytest.raises(LangGraphMissing, match=re.escape(INSTALL)):
        run_e4(sessions=sessions, make_client=make_client, items=items(),
               plans=load_fault_plans(E4_FILE), limits=LIMITS, langgraph=True)  # fmt: skip
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Run)) == 0


def test_without_the_package_the_e4_command_exits_2_with_the_hint(
    no_langgraph: None, engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.cli import app
    from tests.eval.test_e4_runner import items, make_client_factory
    from tests.helpers.cli import strip_ansi

    _, make_client = make_client_factory()
    monkeypatch.setattr("mkc.cli.make_client", lambda settings, tracers: make_client(tracers))
    path = tmp_path / "items.yaml"
    path.write_text(yaml.safe_dump([s.model_dump() for s in items()]), encoding="utf-8")
    out = tmp_path / "reports"
    result = CliRunner().invoke(app, ["eval", "e4", "--items", str(path), "--out", str(out),
                                      "--langgraph"])  # fmt: skip
    assert result.exit_code == 2, result.output
    assert INSTALL in strip_ansi(result.output)
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Run)) == 0
    assert not out.exists() or not list(out.iterdir())


# --- what the arm may import, and who may import it -----------------------------------------


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found += [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
    return found


def _under(module: str, roots: tuple[str, ...]) -> bool:
    return any(module == root or module.startswith(root + ".") for root in roots)


def test_the_arm_calls_the_model_only_through_the_model_client() -> None:
    """No provider package and no LangChain chat model in the arm: the graph's model node
    calls `ModelClient.chat_with_tools`."""
    sources = _arm_sources()
    assert sources, f"no arm module {ARM}"
    for path in sources:
        modules = _imports(path)
        bad = [m for m in modules
               if _under(m, (*PROVIDER_MODULES, "langchain_core.language_models"))]  # fmt: skip
        assert bad == [], f"{path.name}: {bad}"
    text = "\n".join(p.read_text(encoding="utf-8") for p in sources)
    assert "chat_with_tools" in text and "ModelClient" in text


def test_the_product_path_never_imports_the_arm() -> None:
    """Only E4 and the CLI reach the arm; the harness, worker and API never do (guard)."""
    allowed = {"mkc/eval/e4.py", "mkc/cli.py"}
    for path in sorted(SRC.rglob("*.py")):
        name = path.relative_to(SRC).as_posix()
        if name.startswith(ARM) or name in allowed:
            continue
        hits = [m for m in _imports(path) if _under(m, ("mkc.eval.e4_langgraph",))]
        assert hits == [], name


def test_a_run_stopped_by_a_limit_is_never_scored_as_finished(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """Standing rule 13 (PR #522 F1), on the default two arms so it runs in CI: three steps
    for a run of six. Each arm's run is `stopped`; its case fails and says why (the stop
    reason in its note), and no overhead is computed from stopped no-fault runs."""
    from mkc.eval.e4 import run_e4
    from mkc.harness.faults import load_fault_plans
    from tests.eval.test_e4_runner import E4_FILE, items, make_client_factory

    _, make_client = make_client_factory()
    limits = Limits(max_steps_run=3, max_steps_item=6, backoff_base_s=0.001,
                    backoff_max_s=0.001)  # fmt: skip
    report = run_e4(sessions=sessions, make_client=make_client, items=items(),
                    plans={"no_faults": load_fault_plans(E4_FILE)["no_faults"]},
                    limits=limits)  # fmt: skip
    for mode in ("full", "baseline"):
        a = report["arms"]["no_faults"][mode]
        assert (a["run_state"], a["stop_reason"]) == ("stopped", "run_step_limit"), mode
    cases = {c["key"]: c for c in report["cases"]}
    for key in ("no_faults:full", "no_faults:baseline"):
        assert cases[key]["passed"] is False, key
        assert "run_step_limit" in cases[key].get("note", ""), cases[key]
    assert report["overhead"] == {"time_s": None, "cost_eur": None, "steps": None}


def test_without_the_flag_e4_reports_two_arms(
    engine: Engine, sessions: sessionmaker[Session]
) -> None:
    """The default E4 run is MKC-32's: full and baseline only (guard)."""
    from mkc.eval.e4 import run_e4
    from mkc.harness.faults import load_fault_plans
    from tests.eval.test_e4_runner import E4_FILE, LIMITS, items, make_client_factory

    _, make_client = make_client_factory()
    plans = load_fault_plans(E4_FILE)
    report = run_e4(sessions=sessions, make_client=make_client, items=items(),
                    plans={"no_faults": plans["no_faults"]}, limits=LIMITS)  # fmt: skip
    assert list(report["arms"]["no_faults"]) == ["full", "baseline"]
