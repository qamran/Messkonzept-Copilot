"""MKC-626: the eval Job and the eval database in the Helm chart (decision 296).

Two templates, both off by default, never part of a release in production: the runbook
renders one with `helm template --show-only` and applies it with kubectl.

- `templates/eval-db.yaml`: a Postgres of its own (Deployment and Service), switched by
  `evalDatabase.enabled`, restricted like the other pods, its password from the Secret
  `evalDatabase.secretName`.
- `templates/eval-job.yaml`: a Job running one `mkc eval <evalJob.args> --out /tmp/reports`,
  switched by `evalJob.enabled`; no Helm hook, no retries, a deadline; an init container
  migrates the eval database; `DATABASE_URL` comes only from the eval database's Secret;
  the main Secret is read key by key (`secretKeyRef`), never whole (`envFrom` secretRef),
  so its `DATABASE_URL` never reaches the pod; the template fails when the eval database's
  Secret is empty or the main one.

`scripts/check_helm.py` checks the template text (the docs job, no Helm) and, with
`--rendered-eval FILE`, a rendered Job (CI's kind job renders it with Helm). A test here
renders the chart with Helm when it is installed (skipped otherwise).
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_helm  # noqa: E402

CHART = ROOT / "deploy" / "helm" / "mkc"
JOB = "deploy/helm/mkc/templates/eval-job.yaml"
DB = "deploy/helm/mkc/templates/eval-db.yaml"
VALUES = "deploy/helm/mkc/values.yaml"

RENDERED = """\
---
# Source: mkc/templates/eval-job.yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: mkc-eval-e6
spec:
  backoffLimit: 0
  template:
    spec:
      initContainers:
        - name: migrate
          command: ["alembic", "upgrade", "head"]
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: mkc-eval-db
                  key: DATABASE_URL
      containers:
        - name: eval
          args:
            - "e6"
            - "--out"
            - "/tmp/reports"
          envFrom:
            - configMapRef:
                name: mkc-config
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: mkc-eval-db
                  key: DATABASE_URL
            - name: MKC_DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: mkc-eval-db
                  key: DATABASE_URL
            - name: MKC_OPENROUTER_API_KEY
              valueFrom:
                secretKeyRef:
                  name: mkc-secrets
                  key: MKC_OPENROUTER_API_KEY
                  optional: true
          volumeMounts:
            - name: tmp
              mountPath: /tmp
"""


def _copy(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "deploy", tmp_path / "deploy")
    return tmp_path


def _edit(root: Path, name: str, old: str, new: str) -> list[str]:
    path = root / name
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{name} holds {old!r}"
    path.write_text(text.replace(old, new), encoding="utf-8")
    return check_helm.problems(root)


# --- the template text ----------------------------------------------------------------------


def test_the_head_passes() -> None:
    assert check_helm.problems(ROOT) == []
    assert (ROOT / JOB).is_file() and (ROOT / DB).is_file()


@pytest.mark.parametrize(
    ("name", "old", "new", "word"),
    [
        (VALUES, "evalJob:\n  enabled: false", "evalJob:\n  enabled: true", "evalJob.enabled"),
        (VALUES, "evalDatabase:\n  enabled: false", "evalDatabase:\n  enabled: true",
         "evalDatabase.enabled"),
        (JOB, "if .Values.evalJob.enabled", "if true", "evalJob.enabled"),
        (JOB, "backoffLimit: 0", "backoffLimit: 2", "backoffLimit"),
        (JOB, "readOnlyRootFilesystem: true", "readOnlyRootFilesystem: false", "read-only"),
        (JOB, "mountPath: /tmp\n", "mountPath: /scratch\n", "/tmp"),
        (JOB, "/tmp/reports", "/srv/reports", "/tmp/reports"),
        (JOB, '"alembic", "upgrade", "head"', '"alembic", "current"', "alembic upgrade head"),
        (DB, "if .Values.evalDatabase.enabled", "if true", "evalDatabase.enabled"),
        (DB, "readOnlyRootFilesystem: true", "readOnlyRootFilesystem: false", "read-only"),
        (DB, "app.kubernetes.io/component: eval-db", "app.kubernetes.io/component: api",
         "eval-db"),
    ],
)  # fmt: skip
def test_a_broken_rule_is_reported(
    tmp_path: Path, name: str, old: str, new: str, word: str
) -> None:
    found = _edit(_copy(tmp_path), name, old, new)
    assert any(word in p and Path(name).name in p for p in found), found


def test_a_hook_is_reported(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    found = _edit(
        root, JOB, "kind: Job\n", "kind: Job\n# x\n  annotations:\n    helm.sh/hook: post-upgrade\n"
    )
    assert any("hook" in p for p in found), found


def test_the_whole_main_secret_is_reported(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    found = _edit(
        root,
        JOB,
        "- configMapRef:",
        "- secretRef:\n                name: x\n            - configMapRef:",
    )
    assert any("secretRef" in p and "eval-job.yaml" in p for p in found), found


def test_the_guard_against_the_main_secret_is_required(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    text = (root / JOB).read_text(encoding="utf-8")
    kept = "\n".join(line for line in text.splitlines() if "fail" not in line)
    (root / JOB).write_text(kept + "\n", encoding="utf-8")
    found = check_helm.problems(root)
    assert any("fail" in p and "eval-job.yaml" in p for p in found), found


# --- a rendered Job -------------------------------------------------------------------------


def test_a_good_render_passes() -> None:
    assert check_helm.eval_render_problems(RENDERED) == []


S = " " * 18  # the indent of a secretKeyRef's name and key in RENDERED
E = " " * 12  # the indent of an env or envFrom entry
BAD = [
    (f"{S}name: mkc-eval-db\n{S}key: DATABASE_URL\n{E}- name: MKC_DATABASE_URL",
     f"{S}name: mkc-secrets\n{S}key: DATABASE_URL\n{E}- name: MKC_DATABASE_URL", "production"),
    (f"{E}- configMapRef:", f"{E}- secretRef:\n{E}    name: mkc-secrets\n{E}- configMapRef:",
     "secretRef"),
    ("              mountPath: /tmp\n", "              mountPath: /data\n", "/tmp"),
    (f'{E}- "/tmp/reports"\n', f'{E}- "/data"\n', "/tmp/reports"),
    ("kind: Job", "kind: Pod", "Job"),
    (f"{S}name: mkc-secrets\n{S}key: MKC_OPENROUTER", f"{S}name: other\n{S}key: MKC_OPENROUTER",
     "mkc-secrets"),
]  # fmt: skip


@pytest.mark.parametrize(("old", "new", "word"), BAD)
def test_a_bad_render_is_reported(old: str, new: str, word: str) -> None:
    assert old in RENDERED
    found = check_helm.eval_render_problems(RENDERED.replace(old, new))
    assert any(word in p for p in found), found


def test_the_seed_render_may_read_production_only_as_the_gold_source() -> None:
    seed = RENDERED.replace(
        "          volumeMounts:",
        f"{E}- name: MKC_GOLD_SOURCE_URL\n{E}  valueFrom:\n{E}    secretKeyRef:\n"
        f"{S}name: mkc-secrets\n{S}key: DATABASE_URL\n"
        "          volumeMounts:",
    )  # fmt: skip
    assert check_helm.eval_render_problems(seed, seed=True) == []
    assert check_helm.eval_render_problems(seed) != []


def test_the_script_checks_a_rendered_file(tmp_path: Path) -> None:
    good = tmp_path / "good.yaml"
    good.write_text(RENDERED, encoding="utf-8")
    bad = tmp_path / "bad.yaml"
    bad.write_text(RENDERED.replace("mountPath: /tmp\n", "mountPath: /x\n"), encoding="utf-8")
    script = str(ROOT / "scripts" / "check_helm.py")
    ok = subprocess.run([sys.executable, script, "--rendered-eval", str(good)], check=False)
    assert ok.returncode == 0
    no = subprocess.run([sys.executable, script, "--rendered-eval", str(bad)], check=False)
    assert no.returncode == 1


# --- with Helm (skipped without it) ---------------------------------------------------------

HELM = shutil.which("helm")
ON = ["--set", "image.tag=abc", "--set", "existingSecret=mkc-secrets",
      "--set", "evalJob.enabled=true", "--set", "evalJob.name=e6",
      "--set", "evalJob.modelMode=live",
      "--set-json", 'evalJob.args=["e6","--max-eur","1"]']  # fmt: skip


def _helm(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(HELM), "template", "mkc", str(CHART), *args],
                          capture_output=True, text=True, check=False)  # fmt: skip


@pytest.mark.skipif(HELM is None, reason="helm not installed")
def test_helm_renders_no_eval_by_default() -> None:
    done = _helm("--set", "image.tag=abc")
    assert done.returncode == 0, done.stderr
    names = [line for line in done.stdout.splitlines() if "name: mkc-" in line]
    assert not [n for n in names if "eval" in n], names


@pytest.mark.skipif(HELM is None, reason="helm not installed")
def test_helm_renders_a_safe_job() -> None:
    done = _helm(*ON, "--show-only", "templates/eval-job.yaml")
    assert done.returncode == 0, done.stderr
    assert check_helm.eval_render_problems(done.stdout) == []


@pytest.mark.skipif(HELM is None, reason="helm not installed")
def test_helm_refuses_the_main_secret_for_the_eval_database() -> None:
    done = _helm(*ON, "--set", "evalDatabase.secretName=mkc-secrets")
    assert done.returncode != 0
