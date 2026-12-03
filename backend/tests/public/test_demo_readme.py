"""MKC-43 (feature 61): the README links the public demo (the ticket's second criterion).

The demo is the frontend's `/demo` page on the production host the docs name
(`https://messkonzept-copilot.vercel.app`). `scripts/check_readme.py` keeps passing.
"""

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DEMO_URL = "https://messkonzept-copilot.vercel.app/demo"


def test_the_readme_links_the_public_demo() -> None:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert re.search(rf"\]\({re.escape(DEMO_URL)}/?\)", text), (
        f"README.md needs a link to {DEMO_URL}"
    )


def test_check_readme_still_passes() -> None:
    spec = importlib.util.spec_from_file_location(
        "check_readme", ROOT / "scripts" / "check_readme.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.problems() == []
