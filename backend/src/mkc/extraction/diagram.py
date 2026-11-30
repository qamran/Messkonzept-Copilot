"""`read_diagram` (MKC-26, features 35 and 36, design 8.1; decisions 90 to 92).

One vision call reads a rendered diagram into the topology (meters and components in
`MesskonzeptDraft`'s shapes); code then checks the read against the operator's legend and the
page's text and returns its findings. The model, not this code, re-renders at a higher DPI
when the result is not valid.

The prompt is versioned: `read_diagram.v1.md` in the prompts folder (`MKC_PROMPTS_DIR`, else
`backend/prompts`), its text under "## System" and "## Instruction".
"""

import re
from dataclasses import dataclass
from pathlib import Path

from mkc.config import get_settings

PROMPT_VERSION = "read_diagram.v1"
DEFAULT_PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"


def prompts_dir() -> Path:
    """The prompts folder: the setting `prompts_dir`, else `backend/prompts`."""
    return Path(get_settings().prompts_dir or DEFAULT_PROMPTS_DIR)


@dataclass(frozen=True)
class Prompt:
    version: str
    system: str
    instruction: str


def load_prompt(version: str = PROMPT_VERSION) -> Prompt:
    """The prompt file's "System" and "Instruction" sections, read at each call."""
    text = (prompts_dir() / f"{version}.md").read_text(encoding="utf-8")
    sections = dict(re.findall(r"^## (\w+)\n(.*?)(?=^## |\Z)", text, re.M | re.S))
    missing = {"System", "Instruction"} - set(sections)
    if missing:
        raise ValueError(f"prompt {version} lacks the sections {sorted(missing)}")
    return Prompt(version, sections["System"].strip(), sections["Instruction"].strip())
