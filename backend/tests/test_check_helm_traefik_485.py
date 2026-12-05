"""MKC-485 item 1 (coordinator ruling 2): k3s' Traefik keeps the visitor's address.

All public visitors shared one rate-limit bucket: k3s' ServiceLB hides the visitor's address
behind the Traefik service. The fix is `externalTrafficPolicy: Local` on that service, set
through a k3s `HelmChartConfig` manifest in the repo. The coordinator copies it to
`/var/lib/rancher/k3s/server/manifests/traefik-config.yaml` on the VM after the merge.

Pinned interface (the development agent builds it):

- The manifest `deploy/vm/traefik-config.yaml`: `apiVersion: helm.cattle.io/v1`,
  `kind: HelmChartConfig`, `metadata: {name: traefik, namespace: kube-system}`, and
  `spec.valuesContent` a YAML string that sets `service.spec.externalTrafficPolicy: Local`
  (the Traefik chart's `service.spec` map).
- `scripts/check_helm.py`'s `problems(root)` (which CI's docs job runs with bare python3, so
  the check reads text, no `yaml`) reports a problem naming `traefik-config.yaml` when the
  file is missing, its kind, name or namespace is wrong, or it does not set
  `externalTrafficPolicy: Local` outside a comment.
"""

import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_helm  # noqa: E402

MANIFEST = Path("deploy/vm/traefik-config.yaml")

VALID = """\
# MKC-485: keep the visitor's address (decision 197).
apiVersion: helm.cattle.io/v1
kind: HelmChartConfig
metadata:
  name: traefik
  namespace: kube-system
spec:
  valuesContent: |-
    service:
      spec:
        externalTrafficPolicy: Local
"""


def _traefik(found: list[str]) -> list[str]:
    return [p for p in found if "traefik-config.yaml" in p]


def _root(tmp_path: Path, manifest: str | None) -> Path:
    shutil.copytree(ROOT / "deploy", tmp_path / "deploy")
    path = tmp_path / MANIFEST
    path.unlink(missing_ok=True)
    if manifest is not None:
        path.write_text(manifest, encoding="utf-8")
    return tmp_path


def test_the_repository_sets_local_on_the_traefik_service() -> None:
    path = ROOT / MANIFEST
    assert path.is_file(), f"{MANIFEST} missing"
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert manifest["apiVersion"] == "helm.cattle.io/v1"
    assert manifest["kind"] == "HelmChartConfig"
    assert manifest["metadata"] == {"name": "traefik", "namespace": "kube-system"}
    values = manifest["spec"]["valuesContent"]
    assert isinstance(values, str), "valuesContent is a YAML string (k3s HelmChartConfig)"
    assert yaml.safe_load(values)["service"]["spec"]["externalTrafficPolicy"] == "Local"


def test_check_helm_passes_the_repository() -> None:
    assert check_helm.problems(ROOT) == []


def test_a_valid_manifest_adds_no_problem(tmp_path: Path) -> None:
    """Guard: the pinned shape passes the check."""
    assert _traefik(check_helm.problems(_root(tmp_path, VALID))) == []


@pytest.mark.parametrize(
    "manifest",
    [
        pytest.param(None, id="missing"),
        pytest.param(VALID.replace("Local", "Cluster"), id="cluster"),
        pytest.param(VALID.replace("        externalTrafficPolicy: Local\n", ""), id="unset"),
        pytest.param(
            VALID.replace("externalTrafficPolicy: Local", "# externalTrafficPolicy: Local"),
            id="only-in-a-comment",
        ),
        pytest.param(VALID.replace("namespace: kube-system", "namespace: mkc"), id="namespace"),
        pytest.param(VALID.replace("name: traefik", "name: mkc"), id="name"),
        pytest.param(VALID.replace("kind: HelmChartConfig", "kind: HelmChart"), id="kind"),
    ],
)
def test_check_helm_refuses_a_manifest_without_local(tmp_path: Path, manifest: str | None) -> None:
    found = check_helm.problems(_root(tmp_path, manifest))
    assert _traefik(found), found
