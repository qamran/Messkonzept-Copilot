"""Check the Helm chart in deploy/helm/mkc/ against the MKC-9 rules.

Static text checks only (the docs job runs this with bare python3, without Helm).
`helm lint` and the install on kind run in the CI job `kind`.

- The chart files exist: Chart.yaml, values.yaml, ci-values.yaml and the templates
  for the API and worker Deployments, the Service, the Ingress and the Secret.
- API Deployment: replicas from values; startup, readiness and liveness probes; resources.
- Worker Deployment: `replicas: 1` written in the template; `strategy: Recreate`;
  `terminationGracePeriodSeconds` of at least 300 (the turn budget, decision 42);
  readiness and liveness probes that run `mkc-worker-health`; the heartbeat file set;
  resources.
- Both Deployments: non-root, read-only root filesystem, no privilege escalation,
  settings and secrets through `envFrom`.
- Ingress: `ingressClassName`, TLS with a secret name and the cert-manager annotation.
- Secret: built from `.Values.secrets`, skipped when `existingSecret` is set.
- values.yaml: no secret values (`secrets: {}`), no `latest` image tag, and resource
  requests and limits for the API and the worker.
- ci-values.yaml (the kind test): Ingress and TLS switched on, so the API server checks them.
- Migrations (MKC-11.1, decision 48): a hook Job runs `alembic upgrade head` before install
  and upgrade, with the same restricted security context as the pods, no retries and a
  deadline. With a chart-built Secret it reads a hook Secret of its own, because on a fresh
  install the chart's Secret doesn't exist yet when pre-install hooks run.
- Backups (MKC-11.4): a CronJob runs `mkc-backup`, off by default (`backup.enabled: false`),
  never two at once, with deadlines, history limits, a time zone, the restricted security
  context and a size-limited emptyDir as the work directory. The production values switch
  it on.
- Model mode (MKC-313): the chart's values.yaml sets `MKC_MODEL_MODE: live` (production makes
  live model calls through the OpenRouter key in mkc-secrets); ci-values.yaml sets `replay`, so
  the kind test never calls a provider; the production values don't override the mode.
- CORS (MKC-439, decision 164): the production values leave `MKC_CORS_ORIGIN_REGEX` empty
  (or unset). Vercel builds no previews since decision 163, so a pattern would only widen
  CORS and the token's `azp` check to look-alike hosts.
- Traefik (MKC-485, decision 198): deploy/vm/traefik-config.yaml is a k3s HelmChartConfig
  named `traefik` in `kube-system` whose valuesContent sets
  `service.spec.externalTrafficPolicy: Local` (outside a comment), so Traefik sees the
  visitor's address and the public demo counts each visitor apart.
- Evals in production (MKC-626, decision 296): templates/eval-db.yaml (a Postgres of its own,
  component eval-db) and templates/eval-job.yaml (one `mkc eval` run), both off by default
  (`evalDatabase.enabled`, `evalJob.enabled`), restricted, never a Helm hook. The Job: no
  retries, a deadline, an init container that runs `alembic upgrade head`, reports to
  `/tmp/reports` on an emptyDir at /tmp, the Secret only key by key (no envFrom secretRef),
  and a `fail` when the eval database's Secret is the main one. `--rendered-eval FILE`
  (`--seed` for the seed run) checks a Job rendered by Helm: DATABASE_URL only from a Secret
  other than the main one (`--main-secret`, default mkc-secrets), the main Secret read key by
  key, /tmp mounted, `--out /tmp/reports`; production's URL only as MKC_GOLD_SOURCE_URL in
  the seed run.
- Per-Job settings (MKC-365.1, decision 325): `evalJob.env` defaults to `{}` and the template
  `fail`s on a secret or database name in it; a rendered Job sets no database URL, no
  `*_API_KEY`, no `*_SECRET_KEY` and no `MKC_STORAGE_*` as a plain value. MKC-365.2
  (decision 326): the template compares `upper $k` and refuses `MKC_BACKUP_UPLOAD_URL`; the
  rendered-Job check reads names in any case and reports that name too.

Usage: python scripts/check_helm.py  (exit code 0 = ok, 1 = problems)
       python scripts/check_helm.py --rendered-eval FILE [--seed] [--main-secret NAME]
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHART = Path("deploy/helm/mkc")
FILES = [
    "Chart.yaml",
    "values.yaml",
    "ci-values.yaml",
    "templates/_helpers.tpl",
    "templates/api-deployment.yaml",
    "templates/worker-deployment.yaml",
    "templates/service.yaml",
    "templates/ingress.yaml",
    "templates/secret.yaml",
    "templates/migrate-job.yaml",
    "templates/migrate-secret.yaml",
    "templates/backup-cronjob.yaml",
    "templates/eval-db.yaml",
    "templates/eval-job.yaml",
]
PRODUCTION_VALUES = Path("deploy/vm/values-production.yaml")
TRAEFIK_CONFIG = Path("deploy/vm/traefik-config.yaml")
TRAEFIK = {
    r"^apiVersion:\s*helm\.cattle\.io/v1\s*$": "have apiVersion helm.cattle.io/v1",
    r"^kind:\s*HelmChartConfig\s*$": "be a HelmChartConfig",
    r"^  name:\s*traefik\s*$": "be named traefik (the k3s HelmChart it customizes)",
    r"^  namespace:\s*kube-system\s*$": "be in the kube-system namespace",
    r"^\s+externalTrafficPolicy:\s*['\"]?Local['\"]?\s*$": (
        "set service.spec.externalTrafficPolicy: Local (keep the visitor's address)"
    ),
}
MIN_GRACE_SECONDS = 300

BOTH_DEPLOYMENTS = {
    r"runAsNonRoot:\s*true": "run as non-root (runAsNonRoot: true)",
    r"readOnlyRootFilesystem:\s*true": "use a read-only root filesystem",
    r"allowPrivilegeEscalation:\s*false": "forbid privilege escalation",
    r"envFrom:": "load settings and secrets with envFrom",
    r"secretRef:": "load the Secret with envFrom/secretRef",
    r"readinessProbe:": "have a readinessProbe",
    r"livenessProbe:": "have a livenessProbe",
    r"resources:": "set resources",
}
API = {
    r"replicas:\s*\{\{-?\s*\.Values\.api\.replicas\b": "take replicas from .Values.api.replicas",
    r"startupProbe:": "have a startupProbe",
    r"path:\s*/health\b": "probe /health",
}
WORKER = {
    r"^\s*replicas:\s*1\s*$": "have 'replicas: 1' written in the template (one worker, lease)",
    r"type:\s*Recreate\b": "use 'strategy: type: Recreate' (never two workers at once)",
    r"mkc-worker-health": "probe with mkc-worker-health",
    r"MKC_WORKER_HEARTBEAT_FILE": "set MKC_WORKER_HEARTBEAT_FILE",
    r"\"mkc-worker\"|- mkc-worker\s*$": "run the mkc-worker command",
}
INGRESS = {
    r"ingressClassName:": "set ingressClassName",
    r"cert-manager\.io/cluster-issuer": "carry the cert-manager.io/cluster-issuer annotation",
    r"^\s*tls:": "have a tls section",
    r"secretName:": "name the TLS secret",
}
SECRET = {
    r"kind:\s*Secret\b": "be a Secret",
    r"\.Values\.secrets\b": "be built from .Values.secrets",
    r"existingSecret": "be skipped when existingSecret is set",
}
RESTRICTED = {
    r"runAsNonRoot:\s*true": "run as non-root (runAsNonRoot: true)",
    r"readOnlyRootFilesystem:\s*true": "use a read-only root filesystem",
    r"allowPrivilegeEscalation:\s*false": "forbid privilege escalation",
    r"drop:\s*\[\s*\"?ALL\"?\s*\]": "drop all capabilities",
    r"type:\s*RuntimeDefault\b": "use the RuntimeDefault seccomp profile",
}
MIGRATE_JOB = {
    r"kind:\s*Job\b": "be a Job",
    r"\.Values\.migrations\.enabled\b": "be switched by .Values.migrations.enabled",
    r"helm\.sh/hook:\s*['\"]?pre-install,pre-upgrade['\"]?": "be a pre-install,pre-upgrade hook",
    r"helm\.sh/hook-delete-policy:\s*['\"]?before-hook-creation": (
        "use hook-delete-policy before-hook-creation"
    ),
    r"\"alembic\",\s*\"upgrade\",\s*\"head\"": "run alembic upgrade head",
    r"backoffLimit:\s*0\s*$": "not retry (backoffLimit: 0): a failed migration fails the release",
    r"activeDeadlineSeconds:\s*\d+": "set activeDeadlineSeconds",
    r"restartPolicy:\s*Never\b": "use restartPolicy: Never",
    r"secretRef:": "load the database secret with envFrom/secretRef",
    r"existingSecret": "use existingSecret when set, else the hook Secret",
}
MIGRATE_SECRET = {
    r"kind:\s*Secret\b": "be a Secret",
    r"helm\.sh/hook:\s*['\"]?pre-install,pre-upgrade['\"]?": "be a pre-install,pre-upgrade hook",
    r"helm\.sh/hook-weight:\s*['\"]?-\d+": "have a negative hook-weight (created before the Job)",
    r"\.Values\.secrets\b": "be built from .Values.secrets",
    r"existingSecret": "be skipped when existingSecret is set",
}
BACKUP_CRONJOB = {
    r"kind:\s*CronJob\b": "be a CronJob",
    r"\{\{-?\s*if\s+\.Values\.backup\.enabled\b": "be switched by .Values.backup.enabled",
    r"schedule:\s*\{\{[^}]*\.Values\.backup\.schedule\b": "take the schedule from values",
    r"timeZone:\s*\{\{[^}]*\.Values\.backup\.timeZone\b": "take the time zone from values",
    r"concurrencyPolicy:\s*Forbid\b": "never run two backups at once (concurrencyPolicy: Forbid)",
    r"startingDeadlineSeconds:\s*\d+": "set startingDeadlineSeconds",
    r"activeDeadlineSeconds:\s*\d+": "set activeDeadlineSeconds",
    r"backoffLimit:\s*[01]\s*$": "retry at most once (backoffLimit 0 or 1)",
    r"successfulJobsHistoryLimit:\s*\d+": "limit the successful job history",
    r"failedJobsHistoryLimit:\s*\d+": "limit the failed job history",
    r"restartPolicy:\s*Never\b": "use restartPolicy: Never",
    r"\"mkc-backup\"": "run mkc-backup",
    r"MKC_BACKUP_DIR": "set MKC_BACKUP_DIR to the work volume",
    r"emptyDir:\s*\n\s*sizeLimit:": "use an emptyDir with a sizeLimit as the work directory",
    r"secretRef:": "load the secrets with envFrom/secretRef",
}


# MKC-626 (decision 296): the eval Job and the eval database.
EVAL_JOB = {
    r"kind:\s*Job\b": "be a Job",
    r"\{\{-?\s*if\s+\.Values\.evalJob\.enabled\b": "be switched by .Values.evalJob.enabled",
    r"backoffLimit:\s*0\s*$": "not retry (backoffLimit: 0): a rerun pays twice",
    r"activeDeadlineSeconds:\s*\S+": "set activeDeadlineSeconds",
    r"restartPolicy:\s*Never\b": "use restartPolicy: Never",
    r"initContainers:[\s\S]*\"alembic\",\s*\"upgrade\",\s*\"head\"[\s\S]*containers:": (
        "migrate the eval database first (an init container: alembic upgrade head)"
    ),
    r"mountPath:\s*/tmp\s*$": "mount an emptyDir at /tmp (the root file system is read-only)",
    r"\"/tmp/reports\"": "write the reports to --out /tmp/reports",
    r"secretKeyRef:\s*\n\s*name:\s*\{\{\s*\$db\s*\}\}\s*\n\s*key:\s*DATABASE_URL": (
        "take DATABASE_URL from the eval database's Secret ($db)"
    ),
    r"\{\{-?\s*if\s+eq\s+\$db\s+\$main\s*\}\}\s*\n\{\{-?\s*fail\b": (
        "fail when the eval database's Secret is the main one"
    ),
    r"\{\{-?\s*fail\s+\(printf\s+\"evalJob\.env\.": (
        "fail on a secret or database name in evalJob.env (decision 325)"
    ),
    r"\$\w+\s*:=\s*upper\s+\$k\b": (  # MKC-365.2, decision 326
        "compare evalJob.env names in upper case (upper $k): the settings read them without case"
    ),
    r"\$refused\s*:=\s*list\b[^\n]*\"MKC_BACKUP_UPLOAD_URL\"": (
        "refuse MKC_BACKUP_UPLOAD_URL (a secret) in evalJob.env"
    ),
}
EVAL_JOB_FORBIDDEN = {
    r"helm\.sh/hook": "not be a Helm hook (a deploy must never start an eval)",
    r"\bsecretRef:": "not load a whole Secret (envFrom secretRef): read the keys one by one",
}
EVAL_DB = {
    r"kind:\s*Deployment\b": "be a Deployment",
    r"kind:\s*Service\b": "have a Service",
    r"\{\{-?\s*if\s+\.Values\.evalDatabase\.enabled\b": (
        "be switched by .Values.evalDatabase.enabled"
    ),
    r"app\.kubernetes\.io/component:\s*eval-db\b": "label its pods component eval-db",
    r"mountPath:\s*/var/lib/postgresql/data\s*$": "keep its data on an emptyDir",
}


def _text(root: Path, name: str) -> str:
    lines = (root / CHART / name).read_text(encoding="utf-8").splitlines()
    return "\n".join(line for line in lines if not line.lstrip().startswith("#"))


def _require(rel: str, text: str, rules: dict[str, str]) -> list[str]:
    return [f"{rel}: must {what}" for pattern, what in rules.items()
            if not re.search(pattern, text, re.MULTILINE)]


def _grace_problems(rel: str, text: str) -> list[str]:
    match = re.search(r"terminationGracePeriodSeconds:\s*(\d+)\s*$", text, re.MULTILINE)
    if not match:
        return [f"{rel}: must set a numeric terminationGracePeriodSeconds"]
    if int(match.group(1)) < MIN_GRACE_SECONDS:
        return [f"{rel}: terminationGracePeriodSeconds {match.group(1)} is below "
                f"{MIN_GRACE_SECONDS} (the turn budget, decision 42)"]
    return []


def _values_problems(rel: str, text: str) -> list[str]:
    found: list[str] = []
    if not re.search(r"^secrets:\s*\{\}\s*$", text, re.MULTILINE):
        found.append(f"{rel}: must hold no secret values ('secrets: {{}}')")
    if re.search(r"^\s*tag:\s*['\"]?latest['\"]?\s*$", text, re.MULTILINE):
        found.append(f"{rel}: image tag must not be 'latest'")
    for part in ("api", "worker"):
        body = _block(text, part)
        for key in ("requests", "limits"):
            if not re.search(rf"^    {key}:\s*$", body, re.MULTILINE):
                found.append(f"{rel}: {part}.resources.{key} must be set")
    if not re.search(r"^  enabled:\s*true\s*$", _block(text, "migrations"), re.MULTILINE):
        found.append(f"{rel}: migrations.enabled must default to true")
    if not re.search(r"^  enabled:\s*false\s*$", _block(text, "backup"), re.MULTILINE):
        found.append(f"{rel}: backup.enabled must default to false (on in production values)")
    for key in ("evalDatabase", "evalJob"):  # MKC-626
        if not re.search(r"^  enabled:\s*false\s*$", _block(text, key), re.MULTILINE):
            found.append(f"{rel}: {key}.enabled must default to false (never on in a release)")
    if not re.search(r"^  env:\s*\{\}\s*$", _block(text, "evalJob"), re.MULTILINE):
        found.append(f"{rel}: evalJob.env must default to {{}} (set per Job, decision 325)")
    return found


def _production_problems(root: Path) -> list[str]:
    rel = PRODUCTION_VALUES.as_posix()
    path = root / PRODUCTION_VALUES
    if not path.is_file():
        return [f"{rel}: file missing"]
    text = path.read_text(encoding="utf-8")
    if not re.search(r"^  enabled:\s*true\s*$", _block(text, "backup"), re.MULTILINE):
        return [f"{rel}: must switch the nightly backup on (backup.enabled: true)"]
    pattern = _env_value(text, "MKC_CORS_ORIGIN_REGEX")
    if pattern:
        return [f"{rel}: env.MKC_CORS_ORIGIN_REGEX must be empty in production (found "
                f"{pattern!r}; no previews since decision 163, decision 164)"]
    return []


def _traefik_problems(root: Path) -> list[str]:
    rel = TRAEFIK_CONFIG.as_posix()
    path = root / TRAEFIK_CONFIG
    if not path.is_file():
        return [f"{rel}: file missing (decision 198)"]
    lines = path.read_text(encoding="utf-8").splitlines()
    text = "\n".join(line for line in lines if not line.lstrip().startswith("#"))
    return _require(rel, text, TRAEFIK)


def _env_value(text: str, name: str) -> str:
    """The value of `name` under the top-level `env:` key, unquoted; '' when unset or empty."""
    match = re.search(rf"^  {re.escape(name)}:(.*)$", _block(text, "env"), re.MULTILINE)
    if not match:
        return ""
    value = re.sub(r"(?:^|\s)#.*$", "", match.group(1)).strip()
    return value.strip("'\"")


def _model_mode(text: str) -> str | None:
    """`MKC_MODEL_MODE` under the top-level `env:` key, or None when it isn't set."""
    match = re.search(r"^  MKC_MODEL_MODE:\s*['\"]?([a-z]+)['\"]?\s*$", _block(text, "env"),
                      re.MULTILINE)
    return match.group(1) if match else None


def _model_mode_problems(root: Path) -> list[str]:
    found: list[str] = []
    for name, want in [("values.yaml", "live"), ("ci-values.yaml", "replay")]:
        mode = _model_mode(_text(root, name))
        if mode != want:
            found.append(f"{(CHART / name).as_posix()}: env.MKC_MODEL_MODE must be '{want}', "
                         f"not {mode!r}")
    production = root / PRODUCTION_VALUES
    if production.is_file():
        mode = _model_mode(production.read_text(encoding="utf-8"))
        if mode is not None:
            found.append(f"{PRODUCTION_VALUES.as_posix()}: must not override env.MKC_MODEL_MODE "
                         f"(found {mode!r}; the chart sets 'live')")
    return found


def _block(text: str, key: str) -> str:
    """The indented lines under a top-level key."""
    match = re.search(rf"^{re.escape(key)}:\s*\n((?:[ \t].*\n|\s*\n)*)", text + "\n", re.MULTILINE)
    return match.group(1) if match else ""


def _ci_values_problems(rel: str, text: str) -> list[str]:
    block = _block(text, "ingress")
    found: list[str] = []
    if not re.search(r"^  enabled:\s*true\s*$", block, re.MULTILINE):
        found.append(f"{rel}: must switch the Ingress on (ingress.enabled: true)")
    if not re.search(r"^  tls:\s*\n(?:    .*\n)*?    enabled:\s*true\s*$", block, re.MULTILINE):
        found.append(f"{rel}: must switch TLS on (ingress.tls.enabled: true)")
    return found


def problems(root: Path = ROOT) -> list[str]:
    missing = [f"{(CHART / name).as_posix()}: file missing" for name in FILES
               if not (root / CHART / name).is_file()]
    if missing:
        return missing
    found: list[str] = []
    for name, rules in [
        ("templates/api-deployment.yaml", {**BOTH_DEPLOYMENTS, **API}),
        ("templates/worker-deployment.yaml", {**BOTH_DEPLOYMENTS, **WORKER}),
        ("templates/ingress.yaml", INGRESS),
        ("templates/secret.yaml", SECRET),
        ("templates/migrate-job.yaml", {**RESTRICTED, **MIGRATE_JOB}),
        ("templates/migrate-secret.yaml", MIGRATE_SECRET),
        ("templates/backup-cronjob.yaml", {**RESTRICTED, **BACKUP_CRONJOB}),
        ("templates/eval-db.yaml", {**RESTRICTED, **EVAL_DB}),
        ("templates/eval-job.yaml", {**RESTRICTED, **EVAL_JOB}),
    ]:
        found += _require((CHART / name).as_posix(), _text(root, name), rules)
    job = (CHART / "templates/eval-job.yaml").as_posix()
    found += [f"{job}: must {what}" for pattern, what in EVAL_JOB_FORBIDDEN.items()
              if re.search(pattern, _text(root, "templates/eval-job.yaml"), re.MULTILINE)]
    worker = "templates/worker-deployment.yaml"
    found += _grace_problems((CHART / worker).as_posix(), _text(root, worker))
    found += _values_problems((CHART / "values.yaml").as_posix(), _text(root, "values.yaml"))
    found += _ci_values_problems((CHART / "ci-values.yaml").as_posix(),
                                 _text(root, "ci-values.yaml"))
    found += _production_problems(root)
    found += _model_mode_problems(root)
    found += _traefik_problems(root)
    return found


SECRET_ENV = re.compile(
    r"^\s*- name:\s*(\S+)\s*\n\s*valueFrom:\s*\n\s*secretKeyRef:\s*\n"
    r"\s*name:\s*['\"]?([^'\"\s]+)['\"]?\s*\n\s*key:\s*['\"]?([^'\"\s]+)", re.MULTILINE)


PLAIN_ENV = re.compile(r"^\s*- name:\s*['\"]?([^'\"\s]+)['\"]?\s*\n\s*value:", re.MULTILINE)


def _secret_or_url(env: str) -> bool:
    """MKC-365.1 (decision 325): a name evalJob.env may never set as a plain value, in any case
    (MKC-365.2, decision 326: the settings read env names without case)."""
    name = env.upper()
    return (name in ("DATABASE_URL", "MKC_DATABASE_URL", "MKC_GOLD_SOURCE_URL",
                     "MKC_BACKUP_UPLOAD_URL")
            or name.endswith(("_API_KEY", "_SECRET_KEY")) or name.startswith("MKC_STORAGE_"))


def eval_render_problems(text: str, *, seed: bool = False, main: str = "mkc-secrets") -> list[str]:
    """MKC-626: a Job rendered from templates/eval-job.yaml by Helm."""
    rel = "rendered eval Job"
    found: list[str] = []
    if not re.search(r"^kind:\s*Job\s*$", text, re.MULTILINE):
        found.append(f"{rel}: must be a Job (kind: Job)")
    refs = SECRET_ENV.findall(text)
    urls = [(s, k) for env, s, k in refs if env in ("DATABASE_URL", "MKC_DATABASE_URL")]
    if not urls or any(secret == main for secret, _ in urls):
        found.append(f"{rel}: DATABASE_URL must come only from the eval database's Secret, "
                     f"never from {main} (the production database)")
    for env, secret, key in refs:
        production = secret == main and key in ("DATABASE_URL", "MKC_DATABASE_URL")
        if production and not (seed and env == "MKC_GOLD_SOURCE_URL"):
            found.append(f"{rel}: {env} reads the production database URL from {main}; "
                         "only the seed run may, as MKC_GOLD_SOURCE_URL")
    if not any(secret == main for _, secret, _ in refs):
        found.append(f"{rel}: must read the provider keys from {main}, key by key")
    for env in PLAIN_ENV.findall(text):
        if _secret_or_url(env):
            found.append(f"{rel}: {env} is set as a plain value; a secret or database URL "
                         "comes only from a secretKeyRef (decision 325)")
    if re.search(r"\bsecretRef:", text):
        found.append(f"{rel}: must not load a whole Secret (envFrom secretRef)")
    if not re.search(r"^\s*mountPath:\s*/tmp\s*$", text, re.MULTILINE):
        found.append(f"{rel}: must mount an emptyDir at /tmp")
    if not seed and not re.search(
        r"^\s*- ['\"]?--out['\"]?\s*\n\s*- ['\"]?/tmp/reports['\"]?\s*$", text, re.MULTILINE
    ):
        found.append(f"{rel}: must pass --out /tmp/reports")
    return found


def _main(argv: list[str]) -> list[str]:
    if "--rendered-eval" not in argv:
        return problems()
    path = Path(argv[argv.index("--rendered-eval") + 1])
    main = argv[argv.index("--main-secret") + 1] if "--main-secret" in argv else "mkc-secrets"
    return eval_render_problems(path.read_text(encoding="utf-8"), seed="--seed" in argv,
                                main=main)


if __name__ == "__main__":
    found = _main(sys.argv[1:])
    for p in found:
        print(p)
    sys.exit(1 if found else 0)
