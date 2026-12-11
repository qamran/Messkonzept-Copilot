"""MKC-365.2: the #671 follow-ups to the `evalJob.env` guard (decision 325, amended by 326).

pydantic-settings matches env names without case, so `evalJob.env.database_url` would reach
the settings as the database URL. The template therefore compares `upper $k` with every
refused name, prefix and suffix (and `evalJob.secretKeys`), and keeps `$k` as written in its
`fail` message. `MKC_BACKUP_UPLOAD_URL` (a `SecretStr`) is refused too.

`scripts/check_helm.py` checks both in the template text, and on a rendered Job reports a
refused name in any case, and `MKC_BACKUP_UPLOAD_URL`, set as a plain value. The Helm tests
render the chart (skipped without Helm; CI's `backend` job has it).
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_helm  # noqa: E402

from tests.test_check_helm_eval_env_365 import HELM, JOB, _copy, _helm, _with_plain  # noqa: E402


def test_the_head_compares_upper_names_and_refuses_the_backup_url() -> None:
    assert check_helm.problems(ROOT) == []
    text = (ROOT / JOB).read_text(encoding="utf-8")
    assert "upper $k" in text
    assert '"MKC_BACKUP_UPLOAD_URL"' in text


@pytest.mark.parametrize(
    ("old", "new", "what"),
    [("upper $k", "$k", "upper"), ('"MKC_BACKUP_UPLOAD_URL"', "", "MKC_BACKUP_UPLOAD_URL")],
)
def test_a_guard_without_it_is_reported(tmp_path: Path, old: str, new: str, what: str) -> None:
    root = _copy(tmp_path)
    path = root / JOB
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")
    found = check_helm.problems(root)
    assert any("eval-job.yaml" in p and what in p for p in found), found


@pytest.mark.parametrize(
    "name",
    ["database_url", "Mkc_Database_Url", "mkc_openrouter_api_key", "mkc_storage_bucket",
     "mkc_langfuse_secret_key", "MKC_BACKUP_UPLOAD_URL", "mkc_backup_upload_url"],
)  # fmt: skip
def test_a_refused_plain_value_in_any_case_is_reported(name: str) -> None:
    found = check_helm.eval_render_problems(_with_plain(name, "x"))
    assert any(name in p and "plain" in p for p in found), found


@pytest.mark.skipif(HELM is None, reason="helm not installed")
@pytest.mark.parametrize(
    "name",
    ["database_url", "mkc_database_url", "mkc_gold_source_url", "mkc_openrouter_api_key",
     "mkc_storage_bucket", "mkc_other_secret_key", "mkc_model_mode", "mkc_eval_keep_alive",
     "home", "Home", "mkc_langfuse_public_key", "MKC_BACKUP_UPLOAD_URL", "mkc_backup_upload_url"],
)  # fmt: skip
def test_helm_refuses_a_name_in_any_case(name: str) -> None:
    done = _helm("--set-string", f"evalJob.env.{name}=x")
    assert done.returncode != 0, done.stdout
    assert f"evalJob.env.{name}" in done.stderr, done.stderr
