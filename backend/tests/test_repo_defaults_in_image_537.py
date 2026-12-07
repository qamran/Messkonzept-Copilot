"""MKC-537, ruling A-16-11: the three readers left with a repo default use the resolvers.

`load_rules_file()` (no path), `mkc gold split` (no `--out`), `mkc gold draft` (no
`--split-file`) and `export_items(blind=True)` (no `split_file`) took the repo file next to
the source (`RULES_FILE`, `GOLD_SPLIT_FILE`), which in the image points into the venv, where
nothing is. They now take `rules_path()` / `split_path()`: the setting, else the repo file,
else the image's path (decision 267).

The image layout is the one of `test_empty_file_settings_537.py`: `src/mkc` copied into a
venv-like folder, a child Python that imports that copy. The child's spy records only the
file the reader is about (by name) and refuses it; every other file works as usual, so
`gold split` can read its `--keys` file and no file is written.
"""

import shutil
from pathlib import Path

import pytest

from tests.test_empty_file_settings_537 import IMAGE_PATHS, SRC, run_in

SPY = """
import pathlib, tempfile
NAME = {name!r}
hits = []
real = {{m: getattr(pathlib.Path, m)
        for m in ("read_text", "read_bytes", "open", "write_bytes", "is_file")}}
def make(m):
    def spy(self, *args, **kwargs):
        if self.name != NAME:
            return real[m](self, *args, **kwargs)
        hits.append(self.as_posix())
        if m == "is_file":
            return True
        raise FileNotFoundError(str(self))
    return spy
for m in real:
    setattr(pathlib.Path, m, make(m))
class Rows:
    def first(self):
        return None
class Session:
    def scalars(self, query):
        return Rows()
def f():
    try:
{call}
    except Exception:
        pass
    return pathlib.PurePosixPath(hits[0]) if hits else None
"""

CALLS = {
    "load_rules_file": (
        "MKC_RULES_FILE",
        "rules.yaml",
        "from mkc.advisor.rules import load_rules_file\nload_rules_file()",
    ),
    "export_items": (
        "MKC_GOLD_SPLIT_FILE",
        "gold_split.yaml",
        "from mkc.gold.exchange import export_items\n"
        "export_items(Session(), blind=True, keys=['stromnetz-berlin/x'])",
    ),
    "gold split --out": (
        "MKC_GOLD_SPLIT_FILE",
        "gold_split.yaml",
        "from typer.testing import CliRunner\n"
        "from mkc.gold.cli import gold_app\n"
        "keys = pathlib.Path(tempfile.mkdtemp()) / 'keys.yaml'\n"
        "keys.write_text('[]\\n', encoding='utf-8')\n"
        "CliRunner().invoke(gold_app, ['split', '--keys', str(keys)])",
    ),
    "gold draft --split-file": (
        "MKC_GOLD_SPLIT_FILE",
        "gold_split.yaml",
        "from typer.testing import CliRunner\n"
        "from mkc.gold.cli import gold_app\n"
        "args = ['draft', '--operator', 'stromnetz-berlin', '--side', 'dev']\n"
        "CliRunner().invoke(gold_app, args)",
    ),
}


def binding(reader: str) -> str:
    _, name, call = CALLS[reader]
    body = "\n".join("        " + line for line in call.splitlines())
    return SPY.format(name=name, call=body)


@pytest.fixture(scope="module")
def image_site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """`src/mkc` copied into a venv-like folder, where the repo defaults point to nothing."""
    site = tmp_path_factory.mktemp("image") / ".venv" / "lib" / "python3.12" / "site-packages"
    shutil.copytree(SRC, site / "mkc", ignore=shutil.ignore_patterns("__pycache__"))
    assert not (site.parent / "data").exists()
    return site


@pytest.mark.parametrize("reader", list(CALLS))
@pytest.mark.parametrize("value", ["", None], ids=["empty", "unset"])
def test_the_default_in_the_image_is_the_image_path(
    image_site: Path, reader: str, value: str | None
) -> None:
    setting = CALLS[reader][0]
    env = {} if value is None else {setting: value}
    data = run_in(image_site, binding(reader), "call", env)
    assert data["path"] == IMAGE_PATHS[setting], f"{reader} ({setting}={value!r}): {data['path']}"


@pytest.mark.parametrize("reader", list(CALLS))
def test_a_set_value_steers_the_default(image_site: Path, reader: str) -> None:
    setting, name, _ = CALLS[reader]
    named = f"/elsewhere/{name}"
    data = run_in(image_site, binding(reader), "call", {setting: named})
    assert data["path"] == named, f"{reader} ({setting}={named}): {data['path']}"
