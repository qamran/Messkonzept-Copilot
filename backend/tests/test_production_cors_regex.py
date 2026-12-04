"""MKC-439 item 3: production sets no `MKC_CORS_ORIGIN_REGEX`.

Since decision 163 Vercel builds no previews, so the pattern for them matches no deployment;
emptying it closes the look-alike-host risk decision 45 accepted. The setting stays a general
mechanism (decision 163 (3)): the chart and `config.py` keep it, production leaves it empty
or drops the key. The exact production origin stays in `MKC_CORS_ORIGINS` and
`MKC_CLERK_AUTHORIZED_PARTIES`.
"""

import re
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_helm  # noqa: E402

VALUES = ROOT / "deploy" / "vm" / "values-production.yaml"
ORIGIN = "https://messkonzept-copilot.vercel.app"
PATTERN = r"'^https://messkonzept-copilot-[a-z0-9-]+-qamran\.vercel\.app$'"


def _env() -> dict[str, object]:
    return yaml.safe_load(VALUES.read_text(encoding="utf-8"))["env"]


def test_production_sets_no_cors_origin_regex() -> None:
    assert _env().get("MKC_CORS_ORIGIN_REGEX") in (None, ""), "no previews since decision 163"


def test_the_exact_production_origin_stays() -> None:
    env = _env()
    assert env["MKC_CORS_ORIGINS"] == ORIGIN
    assert env["MKC_CLERK_AUTHORIZED_PARTIES"] == ORIGIN


def test_the_values_comment_points_to_the_new_decision() -> None:
    assert re.search(r"\bdecision 16[4-6]\b", VALUES.read_text(encoding="utf-8"))


def test_check_helm_refuses_a_production_pattern(tmp_path: Path) -> None:
    shutil.copytree(ROOT / "deploy", tmp_path / "deploy")
    values = tmp_path / "deploy" / "vm" / "values-production.yaml"
    text = values.read_text(encoding="utf-8")
    text = re.sub(r"^  MKC_CORS_ORIGIN_REGEX:.*\n", "", text, flags=re.MULTILINE)
    text = text.replace("env:\n", f"env:\n  MKC_CORS_ORIGIN_REGEX: {PATTERN}\n", 1)
    values.write_text(text, encoding="utf-8")
    found = check_helm.problems(tmp_path)
    assert any("MKC_CORS_ORIGIN_REGEX" in p for p in found), found


def test_check_helm_passes_the_repository() -> None:
    assert check_helm.problems(ROOT) == []


def test_the_regex_comments_no_longer_name_previews_as_its_use() -> None:
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    config = (ROOT / "backend" / "src" / "mkc" / "config.py").read_text(encoding="utf-8")
    assert "e.g. Vercel previews" not in env_example
    assert "for Vercel previews" not in config
