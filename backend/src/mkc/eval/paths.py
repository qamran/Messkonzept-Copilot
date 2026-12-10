"""The eval folder, in the repo and in the image (MKC-626).

Every reader of the eval folder (the report writer, E3, E6, E7, E8, the gate and the Models
page) takes its path from `eval_path`, so a Job in the cluster finds the sets, the candidate
files and the committed reports in the image (`/app/eval`, through `MKC_EVAL_DIR`).
"""

import os
from pathlib import Path

from pydantic import ValidationError

from mkc.config import data_path, get_settings

REPO_EVAL_DIR = Path(__file__).resolve().parents[4] / "eval"
"""The repo's `eval/`; in the image this points into the venv, where nothing is."""


def _eval_dir() -> str:
    """`MKC_EVAL_DIR`. The readers resolve it at import, so another invalid setting must not
    stop the import (`mkc --help`): the command that needs that setting reports it."""
    try:
        return get_settings().eval_dir
    except ValidationError:
        return os.environ.get("MKC_EVAL_DIR", "")


def eval_path(*parts: str) -> Path:
    """A file or folder under the eval folder: `MKC_EVAL_DIR`, else the repo's `eval/`, else
    the image's `/app/eval` (`data_path`, decision 267)."""
    return data_path(_eval_dir(), REPO_EVAL_DIR, "MKC_EVAL_DIR").joinpath(*parts)
