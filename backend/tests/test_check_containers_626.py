"""MKC-626: the backend image gets eval/ as the named build context `eval`.

eval/ lies outside the build context backend/, so the Dockerfile copies it with
`COPY --from=eval` and every build of the image names the context: CI's two build-push
steps (`build-contexts: eval=eval`), Compose's api service (`additional_contexts`, `eval:
./eval`) and the kind smoke test (`--build-context eval=eval`). `scripts/check_containers.py`
accepts `--from=eval` as a named context, not an unpinned image, and fails a build site
without it (a build without the context would pull an image named `eval`).
"""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_containers  # noqa: E402

DOCKERFILE = "backend/Dockerfile"
SITES = [".github/workflows/ci.yml", "compose.yaml", "scripts/kind_smoke.sh"]


def _copy(tmp_path: Path, *names: str) -> Path:
    for name in (DOCKERFILE, *SITES, *names):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, target)
    return tmp_path


def test_the_head_passes() -> None:
    assert check_containers.backend_problems(ROOT) == []
    assert check_containers.eval_context_problems(ROOT) == []


def test_another_named_from_is_still_an_unpinned_image(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    path = root / DOCKERFILE
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("COPY --from=eval ", "COPY --from=evil ", 1), encoding="utf-8")
    found = check_containers.backend_problems(root)
    assert any("'evil' is not pinned" in p for p in found), found


@pytest.mark.parametrize(
    ("name", "old", "new"),
    [
        (".github/workflows/ci.yml", "build-contexts: eval=eval", "build-contexts: x=eval"),
        ("compose.yaml", "eval: ./eval", "evals: ./eval"),
        ("scripts/kind_smoke.sh", "--build-context eval=eval", "--build-context x=eval"),
    ],
)
def test_a_build_without_the_context_fails(tmp_path: Path, name: str, old: str, new: str) -> None:
    root = _copy(tmp_path)
    path = root / name
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{name} names the eval context with {old!r}"
    path.write_text(text.replace(old, new), encoding="utf-8")
    found = check_containers.eval_context_problems(root)
    assert any(name in p for p in found), found


def test_both_ci_build_steps_need_it(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    path = root / ".github/workflows/ci.yml"
    text = path.read_text(encoding="utf-8")
    assert text.count("build-contexts: eval=eval") == 2
    path.write_text(text.replace("build-contexts: eval=eval", "", 1), encoding="utf-8")
    found = check_containers.eval_context_problems(root)
    assert any("ci.yml" in p for p in found), found
