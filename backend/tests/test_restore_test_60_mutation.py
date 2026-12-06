"""MKC-60: gap tests from the test agent's mutation pass (lane file, "Mutation pass").

Each case killed a mutant only in the `docker` tests (CI's `image` job) or not at all; these
run without Docker, so the `backend` job and a local gate catch the same mutants.

- `fetch_latest_dump.py` takes the greatest dump name and ignores junk names (mutants:
  `min` for `max`; a loose name pattern).
- `check_restore_counts.py` fails a missing table whose minimum is 0 (mutant: a missing
  table counted as 0 rows).
- `restore_test.sh` hides a psql `CONTEXT` line of any other shape (mutant: `CONTEXT` lines
  passed through; only the `COPY` form may be shown, rewritten).
"""

import os
import subprocess
import sys
from pathlib import Path

from tests.test_restore_test_60 import (
    BASH,
    JUNK,
    LATEST,
    NOT_A_DUMP,
    OLDER,
    ROOT,
    SECRET,
    SENTINEL,
    TOKEN,
    Bucket,
    Serve,
    _check,
    _dump,
    _left_files,
    needs_bash,
    serve,  # noqa: F401 (the module fixture)
)

FETCH = ROOT / "scripts" / "fetch_latest_dump.py"


def test_the_greatest_dump_name_is_downloaded_and_junk_is_ignored(
    tmp_path: Path,
    serve: Serve,  # noqa: F811
) -> None:
    bucket = Bucket(
        objects={
            OLDER[0]: NOT_A_DUMP,
            JUNK[0]: NOT_A_DUMP,
            LATEST: b"the latest dump",
            OLDER[1]: NOT_A_DUMP,
            JUNK[1]: NOT_A_DUMP,
        }
    )
    done = subprocess.run(
        [sys.executable, str(FETCH), str(tmp_path)],
        env={**os.environ, SECRET: serve(bucket)},
        capture_output=True,
        text=True,
        timeout=120,
    )
    output = done.stdout + done.stderr
    assert done.returncode == 0, output
    assert bucket.fetched == [LATEST], bucket.fetched
    assert Path(done.stdout.strip()).read_bytes() == b"the latest dump"
    assert not any(junk in output for junk in JUNK), output
    assert TOKEN not in output


def test_a_missing_table_with_a_minimum_of_zero_fails(tmp_path: Path) -> None:
    done = _check("messkonzept|3\ngold_item|0\n", "messkonzept|3\n", tmp_path)
    assert done.returncode == 1, done.stdout + done.stderr
    assert "gold_item: MISSING" in done.stdout, done.stdout


CONTEXT_STUB = """#!/bin/sh
case "$*" in
  "container inspect"*) exit 1 ;;
  *" -q") cat >/dev/null
    echo 'ERROR:  new row violates check constraint: "'"$SENTINEL"'"' >&2
    echo 'CONTEXT:  SQL statement "INSERT ... '"$SENTINEL"'"' >&2
    exit 3 ;;
esac
exit 0
"""


@needs_bash
def test_a_context_line_of_another_shape_is_hidden(tmp_path: Path, serve: Serve) -> None:  # noqa: F811
    assert BASH is not None
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "docker").write_text(CONTEXT_STUB, encoding="utf-8", newline="\n")
    (bin_dir / "docker").chmod(0o755)
    bucket = Bucket(objects={LATEST: _dump({"messkonzept": 1})})
    env = {
        **os.environ,
        SECRET: serve(bucket),
        "MKC_RESTORE_DIR": (tmp_path / "download").as_posix(),
        "STUB_DIR": str(bin_dir),
        "SENTINEL": SENTINEL,
    }
    prepend = (
        'd="$STUB_DIR"; case "$d" in [A-Za-z]:*) d="$(cygpath -u "$d")" ;; esac; '
        'PATH="$d:$PATH"; export PATH; exec "$BASH" "$0"'
    )
    done = subprocess.run(
        [BASH, "-c", prepend, str(ROOT / "scripts" / "restore_test.sh")],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    output = done.stdout + done.stderr
    assert done.returncode != 0, output
    assert "psql ERROR" in output, output
    assert SENTINEL not in output and "CONTEXT" not in output, output
    assert not _left_files(tmp_path / "download")
