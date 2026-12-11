"""MKC-365.1: `evalJob.env`, plain settings for one eval Job (decision 325).

A map, empty by default, rendered as plain `env` entries of the `eval` container after the
fixed ones (an `env` entry wins over the ConfigMap's `envFrom`), so one Job can set, say,
`MKC_RUN_MAX_COST_EUR=1.00`. The template refuses (`fail`, nothing rendered) a name that
is a secret or a database URL, or one the Job sets itself:

- `DATABASE_URL`, `MKC_DATABASE_URL`, `MKC_GOLD_SOURCE_URL`;
- any `*_API_KEY`, any `*_SECRET_KEY`, any `MKC_STORAGE_*`, any name in `evalJob.secretKeys`;
- `MKC_MODEL_MODE`, `MKC_EVAL_KEEP_ALIVE`, `HOME` (a second entry would override them).

`scripts/check_helm.py` checks the guard in the template text and the default `env: {}` in
`values.yaml`; on a rendered Job it reports a refused name set as a plain value. The Helm
tests render the chart (skipped without Helm).
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_helm  # noqa: E402

from tests.test_check_helm_eval_626 import RENDERED  # noqa: E402

CHART = ROOT / "deploy" / "helm" / "mkc"
JOB = "deploy/helm/mkc/templates/eval-job.yaml"
VALUES = "deploy/helm/mkc/values.yaml"
E = " " * 12  # the indent of an env entry in RENDERED


def _copy(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "deploy", tmp_path / "deploy")
    return tmp_path


# --- the template text and the values -------------------------------------------------------


def test_the_head_has_the_guard_and_an_empty_default() -> None:
    assert check_helm.problems(ROOT) == []
    text = (ROOT / JOB).read_text(encoding="utf-8")
    assert "$job.env" in text and 'fail (printf "evalJob.env' in text
    values = (ROOT / VALUES).read_text(encoding="utf-8")
    assert "\n  env: {}\n" in values


def test_a_missing_guard_is_reported(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    path = root / JOB
    text = path.read_text(encoding="utf-8")
    kept = [line for line in text.splitlines() if 'fail (printf "evalJob.env' not in line]
    assert len(kept) < len(text.splitlines())
    path.write_text("\n".join(kept) + "\n", encoding="utf-8")
    found = check_helm.problems(root)
    assert any("evalJob.env" in p and "eval-job.yaml" in p for p in found), found


def test_a_default_env_is_reported(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    path = root / VALUES
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("\n  env: {}\n", "\n  env:\n    MKC_X: '1'\n"), encoding="utf-8")
    found = check_helm.problems(root)
    assert any("evalJob.env" in p and "values.yaml" in p for p in found), found


# --- a rendered Job -------------------------------------------------------------------------


def _with_plain(name: str, value: str) -> str:
    entry = f'{E}- name: {name}\n{E}  value: "{value}"\n'
    return RENDERED.replace("          volumeMounts:", entry + "          volumeMounts:")


def test_a_plain_setting_passes() -> None:
    assert check_helm.eval_render_problems(_with_plain("MKC_RUN_MAX_COST_EUR", "1.00")) == []


@pytest.mark.parametrize(
    "name",
    ["DATABASE_URL", "MKC_DATABASE_URL", "MKC_GOLD_SOURCE_URL", "MKC_OPENROUTER_API_KEY",
     "MKC_STORAGE_BUCKET", "MKC_LANGFUSE_SECRET_KEY"],
)  # fmt: skip
def test_a_refused_plain_value_is_reported(name: str) -> None:
    found = check_helm.eval_render_problems(_with_plain(name, "x"))
    assert any(name in p and "plain" in p for p in found), found


# --- with Helm (skipped without it) ---------------------------------------------------------

HELM = shutil.which("helm")
ON = ["--set", "image.tag=abc", "--set", "existingSecret=mkc-secrets",
      "--set", "evalJob.enabled=true", "--set", "evalJob.name=e6",
      "--set", "evalJob.modelMode=live",
      "--set-json", 'evalJob.args=["e6","--max-eur","1"]',
      "--show-only", "templates/eval-job.yaml"]  # fmt: skip
FIXED = ["DATABASE_URL", "MKC_DATABASE_URL", "MKC_MODEL_MODE", "MKC_EVAL_KEEP_ALIVE", "HOME"]


def _helm(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(HELM), "template", "mkc", str(CHART), *ON, *args],
                          capture_output=True, text=True, check=False)  # fmt: skip


def _env_names(rendered: str) -> list[str]:
    body = rendered.split("        - name: eval\n", 1)[1].split("\n          resources:", 1)[0]
    body = body.split("\n          env:\n", 1)[1]
    return [line.split("- name:", 1)[1].strip() for line in body.splitlines()
            if line.startswith(f"{E}- name:")]  # fmt: skip


@pytest.mark.skipif(HELM is None, reason="helm not installed")
def test_helm_renders_the_default_as_before() -> None:
    done = _helm()
    assert done.returncode == 0, done.stderr
    names = _env_names(done.stdout)
    assert names[: len(FIXED)] == FIXED
    assert "MKC_RUN_MAX_COST_EUR" not in done.stdout
    assert check_helm.eval_render_problems(done.stdout) == []


@pytest.mark.skipif(HELM is None, reason="helm not installed")
def test_helm_renders_a_setting_as_a_plain_string() -> None:
    done = _helm("--set-string", "evalJob.env.MKC_RUN_MAX_COST_EUR=1.00")
    assert done.returncode == 0, done.stderr
    assert f'{E}- name: MKC_RUN_MAX_COST_EUR\n{E}  value: "1.00"\n' in done.stdout
    assert _env_names(done.stdout)[-1] == "MKC_RUN_MAX_COST_EUR"
    assert check_helm.eval_render_problems(done.stdout) == []


@pytest.mark.skipif(HELM is None, reason="helm not installed")
@pytest.mark.parametrize(
    "name",
    ["DATABASE_URL", "MKC_DATABASE_URL", "MKC_GOLD_SOURCE_URL", "MKC_OPENROUTER_API_KEY",
     "MKC_OTHER_API_KEY", "MKC_STORAGE_BUCKET", "MKC_STORAGE_ANYTHING", "MKC_LANGFUSE_PUBLIC_KEY",
     "MKC_OTHER_SECRET_KEY", "MKC_MODEL_MODE", "MKC_EVAL_KEEP_ALIVE", "HOME"],
)  # fmt: skip
def test_helm_refuses_a_secret_or_fixed_name(name: str) -> None:
    done = _helm("--set-string", f"evalJob.env.{name}=x")
    assert done.returncode != 0, done.stdout
    assert f"evalJob.env.{name}" in done.stderr, done.stderr
