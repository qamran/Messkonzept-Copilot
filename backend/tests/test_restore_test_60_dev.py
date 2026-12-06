"""MKC-60: the development agent's own cases (written after the code, from the advisor's
review; each was checked red against a mutated or older version where noted).

- `fetch_latest_dump.py`: a malformed link never reaches the output; a link without `/o/`
  is refused; the listing follows `nextStartWith` pages (Oracle's ListObjects pagination).
- `check_restore_counts.py` without an argument checks only the repo's minimums file and
  reads no stdin (CI's `docs` job runs every `scripts/check_*.py` that way).
- `restore_test.sh` on a failed load shows `psql ERROR` and the table and line, never the
  row (a docker stub plays psql's error; no container).
- `check_workflows.restore_problems` refusals the test agent's file does not reach.
"""

import http.server
import json
import os
import re
import subprocess
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import ClassVar
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

from tests.test_restore_test_60 import (
    BASH,
    LATEST,
    OLDER,
    ROOT,
    SECRET,
    SENTINEL,
    TOKEN,
    Bucket,
    Serve,
    _dump,
    _left_files,
    needs_bash,
    serve,  # noqa: F401 (the module fixture)
)

sys.path.insert(0, str(ROOT / "scripts"))
import check_workflows

FETCH = ROOT / "scripts" / "fetch_latest_dump.py"
CHECKER = ROOT / "scripts" / "check_restore_counts.py"
RESTORE = ROOT / ".github" / "workflows" / "restore-test.yml"


def _fetch(link: str, folder: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, SECRET: link}
    return subprocess.run(
        [sys.executable, str(FETCH), str(folder)],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


# --- fetch_latest_dump.py ----------------------------------------------------------------


@pytest.mark.parametrize(
    "link",
    [
        f"https://objectstorage.example.invalid/p/{TOKEN} x/n/ns/b/mkc-backups/o/",
        f"https://objectstorage.example.invalid/p/{TOKEN}\x01/n/ns/b/mkc-backups/o/",
        f"http://[{TOKEN}/n/ns/b/mkc-backups/o/",
    ],
    ids=["space", "control-character", "bad-host"],
)
def test_a_malformed_link_never_reaches_the_output(tmp_path: Path, link: str) -> None:
    done = _fetch(link, tmp_path)
    assert done.returncode != 0
    assert TOKEN not in done.stdout + done.stderr, done.stdout + done.stderr
    assert "Traceback" not in done.stderr, done.stderr


def test_a_link_without_the_object_path_is_refused(tmp_path: Path) -> None:
    done = _fetch(f"https://objectstorage.example.invalid/p/{TOKEN}/n/ns/b/mkc-backups/", tmp_path)
    assert done.returncode != 0
    assert "/o/" in done.stderr and TOKEN not in done.stdout + done.stderr


class _Paged(http.server.BaseHTTPRequestHandler):
    """Two listing pages: the older dump, then (start=<next>) the latest one."""

    base: ClassVar[str]
    asked: ClassVar[list[dict[str, list[str]]]]
    body: ClassVar[bytes]

    def do_GET(self) -> None:
        parts = urlsplit(self.path)
        path = unquote(parts.path)
        if path == self.base:
            query = parse_qs(parts.query)
            self.asked.append(query)
            if query.get("start") == ["next-page"]:
                page = {"objects": [{"name": LATEST}]}
            else:
                page = {"objects": [{"name": OLDER[0]}], "nextStartWith": "next-page"}
            self._send(json.dumps(page).encode())
        elif path == self.base + LATEST:
            self._send(self.body)
        else:
            self.send_response(404)
            self.end_headers()

    def _send(self, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def paged() -> Iterator[tuple[str, list[dict[str, list[str]]]]]:
    base = f"/p/{TOKEN}/n/testns/b/mkc-backups/o/"
    asked: list[dict[str, list[str]]] = []
    handler = type("H", (_Paged,), {"base": base, "asked": asked, "body": b"dump"})
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}{base}", asked
    server.shutdown()


def test_the_listing_follows_next_start_with(
    tmp_path: Path, paged: tuple[str, list[dict[str, list[str]]]]
) -> None:
    link, asked = paged
    done = _fetch(link, tmp_path)
    assert done.returncode == 0, done.stderr
    assert LATEST in done.stderr
    assert Path(done.stdout.strip()).name == LATEST.rsplit("/", 1)[1]
    assert len(asked) == 2, asked
    assert all(q.get("prefix") == ["nightly/"] for q in asked), asked
    assert asked[1].get("start") == ["next-page"], asked


# --- check_restore_counts.py without an argument --------------------------------------------


def test_the_checker_without_an_argument_checks_only_the_repo_file() -> None:
    done = subprocess.run(
        [sys.executable, str(CHECKER)],
        input="not|a|count line\n",
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "restore_minimums.txt" in done.stdout


# --- restore_test.sh: psql's error is cut down -------------------------------------------

PSQL_STUB = """#!/bin/sh
case "$*" in
  "container inspect"*) exit 1 ;;
  *" -q") cat >/dev/null
    echo 'ERROR:  invalid input syntax for type integer: "'"$SENTINEL"'"' >&2
    echo 'CONTEXT:  COPY messkonzept, line 3, column id: "'"$SENTINEL"'"' >&2
    exit 3 ;;
esac
exit 0
"""


@needs_bash
def test_a_failed_load_shows_where_but_not_the_row(tmp_path: Path, serve: Serve) -> None:  # noqa: F811
    assert BASH is not None
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "docker").write_text(PSQL_STUB, encoding="utf-8", newline="\n")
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
    assert "psql stopped in COPY messkonzept, line 3" in output, output
    assert SENTINEL not in output and TOKEN not in output, output
    assert not _left_files(tmp_path / "download")


# --- check_workflows: refusals the test agent's file does not reach ---------------------------


def _problems(tmp_path: Path, text: str) -> list[str]:
    import shutil

    shutil.copytree(ROOT / ".github", tmp_path / ".github")
    (tmp_path / ".github" / "workflows" / "restore-test.yml").write_text(text, encoding="utf-8")
    return [p for p in check_workflows.problems(tmp_path) if "restore-test.yml" in p]


def _head() -> str:
    return RESTORE.read_text(encoding="utf-8")


SCRIPT_RUN = "        run: bash scripts/restore_test.sh\n"
SECRET_REF = "${{ secrets.MKC_BACKUP_READ_URL }}"
SECRET_ENV = f"          MKC_BACKUP_READ_URL: {SECRET_REF}\n"
CHECKOUT_WITH = "          persist-credentials: false\n"
ALWAYS = "        if: always()\n"
REMOVE = '        run: rm -rf "$MKC_RESTORE_DIR"\n'
DISPATCH = "  workflow_dispatch:\n"


def _secret_in_workflow_env(text: str) -> str:
    top = f"env:\n  MKC_BACKUP_READ_URL: {SECRET_REF}\n\npermissions:\n"
    return text.replace(SECRET_ENV, "").replace("permissions:\n", top, 1)


def _second_cron(text: str) -> str:
    return re.sub(r"^(    - cron: .*\n)", r'\1    - cron: "0 1 * * *"\n', text, flags=re.M)


MUTATIONS = {
    "secret-in-run": lambda t: t.replace(
        SCRIPT_RUN, f"        run: URL={SECRET_REF} bash scripts/restore_test.sh\n"
    ),
    "secret-in-with": lambda t: t.replace(
        CHECKOUT_WITH, f"{CHECKOUT_WITH}          token: {SECRET_REF}\n"
    ),
    "second-cron": _second_cron,
    "second-script-step": lambda t: t.replace(
        SCRIPT_RUN, f"{SCRIPT_RUN}      - {SCRIPT_RUN.strip()}\n"
    ),
    "or-true": lambda t: t.replace(SCRIPT_RUN, SCRIPT_RUN.replace(".sh", ".sh || true")),
    "semicolon-true": lambda t: t.replace(SCRIPT_RUN, SCRIPT_RUN.replace(".sh", ".sh; true")),
    "if-on-script-step": lambda t: t.replace(SCRIPT_RUN, "        if: success()\n" + SCRIPT_RUN),
    "last-step-not-always": lambda t: t.replace(ALWAYS, ""),
    "last-step-no-rm": lambda t: t.replace(REMOVE, "        run: echo done\n"),
    "secret-in-workflow-env": _secret_in_workflow_env,
    "workflow-call": lambda t: t.replace(DISPATCH, DISPATCH + "  workflow_call:\n"),
    "inline-on": lambda t: t.replace("on:\n  schedule:", "on: [push]\nx:\n  schedule:"),
}


def test_the_head_restore_workflow_has_the_shapes_these_tests_edit() -> None:
    text = _head()
    for shape in (SCRIPT_RUN, SECRET_ENV, CHECKOUT_WITH, ALWAYS, REMOVE, DISPATCH):
        assert text.count(shape) == 1, shape


@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_the_check_refuses(tmp_path: Path, name: str) -> None:
    text = _head()
    mutated = MUTATIONS[name](text)
    assert mutated != text, "the mutation did not apply"
    assert _problems(tmp_path, mutated), f"check_workflows passed the restore workflow ({name})"
