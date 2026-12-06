"""MKC-60: the monthly restore test's script, run locally against a fixture dump.

Rulings G1 to G3 of the wave 14 lane brief (06.12.2026): the job lists `nightly/` with a read
link, downloads the latest dump, restores it into a throwaway Postgres with
`scripts/restore_backup.sh`, and checks the row counts of the catalogue and gold tables
against minimums kept in the repo. It fails clearly without the read secret. The repo is
public, so it prints only counts and the dump's object name (which carries its UTC date):
no row, no link. The downloaded file is removed.

No real dump and no real link: the dump is a synthetic plain-SQL file in pg_dump's shape
(the `CREATE SCHEMA public;` line `restore_backup.sh` skips, `COPY ... FROM stdin` blocks),
made and gzipped in the test; the bucket is a local HTTP server.

Pinned interfaces (the development agent may change them with a reason in the PR body):

- `scripts/restore_minimums.txt`: one `table|minimum` line per table (the shape of
  `scripts/row_counts.sql`'s output); `#` comments and blank lines are ignored. It names at
  least the catalogue table `messkonzept` and the gold table `gold_item`.
- `python scripts/check_restore_counts.py <minimums file>` reads `table|count` lines on
  stdin; exit 0 when every listed table is there with at least its minimum; exit 1, naming
  the table, when one is below its minimum or missing; non-zero on a malformed line.
- `bash scripts/restore_test.sh` (no arguments), from the repo root:
  - `MKC_BACKUP_READ_URL`: the read-and-list link, ending in `/o/` like the upload link
    (decision 49); unset or empty: non-zero exit with a message naming it, before any
    download or container.
  - Listing (an assumption about Oracle's pre-authenticated requests with object listing;
    the development agent checks it against Oracle's docs and changes the fake if needed):
    `GET <link>` (query parameters such as `?prefix=nightly/` allowed) returns JSON
    `{"objects": [{"name": "nightly/mkc-<UTC>.sql.gz"}, ...]}`; an object is
    `GET <link><name>`.
  - The latest dump is the greatest name of the form `nightly/mkc-<YYYYMMDD>T<HHMMSS>Z.sql.gz`;
    other names under `nightly/` (junk the write-only link could add) are ignored.
  - `MKC_RESTORE_DIR`: the folder the dump is downloaded to; it holds no file afterwards,
    on success and on failure.
  - `MKC_RESTORE_CONTAINER` is passed on to `restore_backup.sh`.
  - Output (stdout and stderr): the object name and one line per checked table with its
    count; never a row value and never the link.

The docker tests run the real `restore_backup.sh` (pgvector/pgvector:pg17). They carry the
`docker` marker, deselected by default (ruling G9); `-m docker` runs them (CI's `image` job).
Selected, they are skipped only when no Docker daemon answers and `CI` is unset.
"""

import gzip
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar
from urllib.parse import unquote, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "restore_test.sh"
CHECKER = ROOT / "scripts" / "check_restore_counts.py"
MINIMUMS = ROOT / "scripts" / "restore_minimums.txt"
SECRET = "MKC_BACKUP_READ_URL"
TOKEN = "par-read-tok-5e1d9c"
SENTINEL = "ROW-SENTINEL-9b7e"
LATEST = "nightly/mkc-20261201T023000Z.sql.gz"
OLDER = ("nightly/mkc-20261115T023000Z.sql.gz", "nightly/mkc-20261130T023000Z.sql.gz")
JUNK = ("nightly/zz-junk.sql.gz", "nightly/mkc-latest.sql.gz")
NOT_A_DUMP = b"not a dump\n"


def _git_bash(git: str | None) -> str | None:
    """Git for Windows' bin/bash.exe from its git.exe, never WSL's (as in test_pre_pr.py)."""
    if not git:
        return None
    for parent in Path(git).resolve().parents[:3]:
        candidate = parent / "bin" / "bash.exe"
        if candidate.is_file():
            return str(candidate)
    return None


BASH = _git_bash(shutil.which("git")) if os.name == "nt" else shutil.which("bash")
needs_bash = pytest.mark.skipif(BASH is None, reason="no POSIX bash (Git Bash on Windows)")


def _docker_up() -> bool:
    if not shutil.which("docker"):
        return False
    try:
        done = subprocess.run(["docker", "info"], capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


# Ruling G9 (coordinator, 06.12.2026): the docker tests pull an image, so they never run in
# CI's `backend` job or a local gate. The `docker` marker is deselected by default
# (pyproject `addopts`); CI's `image` job runs them with `-m docker`, as can a PC with Docker.
# Selected without a Docker daemon they skip, except on CI, where they must run.
_docker_skip = pytest.mark.skipif(
    not os.environ.get("CI") and not _docker_up(),
    reason="no Docker daemon (runs on CI, where it must)",
)


def needs_docker(test: Callable[..., None]) -> Callable[..., None]:
    return pytest.mark.docker(_docker_skip(test))


# --- fixtures: the dump, the bucket, the run ----------------------------------------------


def _minimums() -> dict[str, int]:
    assert MINIMUMS.is_file(), "scripts/restore_minimums.txt missing (the repo's minimums)"
    found: dict[str, int] = {}
    for line in MINIMUMS.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        table, minimum = (part.strip() for part in line.split("|"))
        found[table] = int(minimum)
    return found


def _dump(tables: dict[str, int], bad_row: bool = False) -> bytes:
    """A plain-SQL dump in pg_dump's shape: each table with `rows` rows carrying SENTINEL."""
    lines = [
        "--",
        "-- PostgreSQL database dump (synthetic, MKC-60 test)",
        "--",
        "SET statement_timeout = 0;",
        "SET client_encoding = 'UTF8';",
        "CREATE SCHEMA public;",
    ]
    for table, rows in tables.items():
        lines += [
            f"CREATE TABLE public.{table} (id integer NOT NULL, note text);",
            f"COPY public.{table} (id, note) FROM stdin;",
        ]
        lines += [f"{i}\t{SENTINEL}" for i in range(1, rows + 1)]
        if bad_row:
            lines.append(f"{SENTINEL}\tx")  # not an integer: psql's error names the value
        lines.append("\\.")
    return gzip.compress(("\n".join(lines) + "\n").encode("utf-8"))


@dataclass
class Bucket:
    objects: dict[str, bytes] = field(default_factory=dict)
    listing_status: int = 200
    listed: list[str] = field(default_factory=list)
    fetched: list[str] = field(default_factory=list)
    missed: list[str] = field(default_factory=list)


class _Handler(http.server.BaseHTTPRequestHandler):
    bucket: ClassVar[Bucket]
    base: ClassVar[str]

    def do_GET(self) -> None:
        path = unquote(urlsplit(self.path).path)
        if path == self.base:
            self.bucket.listed.append(self.path)
            if self.bucket.listing_status != 200:
                self._send(self.bucket.listing_status, b'{"code": "InternalError"}')
                return
            names = [{"name": name} for name in self.bucket.objects]
            self._send(200, json.dumps({"objects": names}).encode())
            return
        name = path[len(self.base) :] if path.startswith(self.base) else None
        if name is not None and name in self.bucket.objects:
            self.bucket.fetched.append(name)
            self._send(200, self.bucket.objects[name], "application/octet-stream")
            return
        self.bucket.missed.append(name or path)
        self._send(404, b'{"code": "ObjectNotFound"}')

    def _send(self, status: int, body: bytes, kind: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


Serve = Callable[[Bucket], str]


@pytest.fixture(scope="module")
def serve() -> Iterator[Serve]:
    """Start a fake bucket; returns a function bucket -> read link."""
    servers: list[http.server.ThreadingHTTPServer] = []

    def start(bucket: Bucket) -> str:
        base = f"/p/{TOKEN}/n/testns/b/mkc-backups/o/"
        handler = type("H", (_Handler,), {"bucket": bucket, "base": base})
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_address[1]}{base}"

    yield start
    for server in servers:
        server.shutdown()


@dataclass
class Run:
    code: int
    output: str
    workdir: Path
    docker_calls: list[str]
    bucket: Bucket | None = None


STUB_DOCKER = """#!/bin/sh
echo "docker $*" >> "$STUB_LOG"
if [ -n "${MKC_RESTORE_DIR:-}" ] && [ -d "$MKC_RESTORE_DIR" ]; then
  ls -A "$MKC_RESTORE_DIR" | sed 's/^/in-restore-dir: /' >> "$STUB_LOG"
fi
exit 1
"""


def _run(tmp: Path, env: dict[str, str], stub_docker: bool = False) -> Run:
    """Run restore_test.sh from the repo root; optionally with a docker stub first on PATH."""
    assert SCRIPT.is_file(), "scripts/restore_test.sh missing (the restore test's script)"
    assert BASH is not None
    workdir = tmp / "download"
    log = tmp / "docker.log"
    full = {**os.environ, "MKC_RESTORE_DIR": workdir.as_posix(), **env}
    full.pop("KEEP", None)
    command = [BASH, str(SCRIPT)]
    if stub_docker:
        bin_dir = tmp / "bin"
        bin_dir.mkdir(exist_ok=True)
        (bin_dir / "docker").write_text(STUB_DOCKER, encoding="utf-8", newline="\n")
        (bin_dir / "docker").chmod(0o755)
        full |= {"STUB_DIR": str(bin_dir), "STUB_LOG": str(log)}
        prepend = (
            'd="$STUB_DIR"; '
            'case "$d" in [A-Za-z]:*) d="$(cygpath -u "$d")" ;; esac; '
            'PATH="$d:$PATH"; export PATH; exec "$BASH" "$0"'
        )
        command = [BASH, "-c", prepend, str(SCRIPT)]
    done = subprocess.run(command, cwd=ROOT, env=full, capture_output=True, text=True, timeout=600)
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return Run(done.returncode, done.stdout + done.stderr, workdir, calls)


def _left_files(workdir: Path) -> list[Path]:
    return [p for p in workdir.rglob("*") if p.is_file()] if workdir.exists() else []


def _container() -> str:
    return f"mkc-restore-test-{uuid.uuid4().hex[:8]}"


def _container_exists(name: str) -> bool:
    done = subprocess.run(["docker", "container", "inspect", name], capture_output=True, timeout=30)
    return done.returncode == 0


# --- the minimums file -------------------------------------------------------------------


def test_the_minimums_file_names_the_catalogue_and_gold_tables() -> None:
    minimums = _minimums()
    assert {"messkonzept", "gold_item"} <= set(minimums), minimums
    assert all(value >= 0 for value in minimums.values()), minimums


def test_every_minimum_names_a_real_table() -> None:
    from mkc.db import models  # noqa: F401 (registers the tables)
    from mkc.db.base import Base

    tables = set(Base.metadata.tables)
    unknown = set(_minimums()) - tables
    assert not unknown, f"not a table of the schema: {sorted(unknown)}"


# --- check_restore_counts.py -------------------------------------------------------------


def _check(minimums: str, counts: str, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    assert CHECKER.is_file(), "scripts/check_restore_counts.py missing (the count check)"
    path = tmp_path / "minimums.txt"
    path.write_text(minimums, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(CHECKER), str(path)],
        input=counts,
        capture_output=True,
        text=True,
        timeout=60,
    )


MINS = "# catalogue and gold\nmesskonzept|3\n\ngold_item|2\n"


@pytest.mark.parametrize(
    "counts",
    [
        "gold_item|2\nmesskonzept|3\n",
        "alembic_version|1\ngold_item|5\nmesskonzept|40\nrun|0\n",
    ],
    ids=["equal", "above-with-other-tables"],
)
def test_counts_at_or_above_the_minimums_pass(tmp_path: Path, counts: str) -> None:
    done = _check(MINS, counts, tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_count_below_its_minimum_fails(tmp_path: Path) -> None:
    done = _check(MINS, "gold_item|2\nmesskonzept|2\n", tmp_path)
    assert done.returncode == 1, done.stdout + done.stderr
    assert "messkonzept" in done.stdout + done.stderr


def test_a_missing_table_fails(tmp_path: Path) -> None:
    done = _check(MINS, "messkonzept|3\n", tmp_path)
    assert done.returncode == 1, done.stdout + done.stderr
    assert "gold_item" in done.stdout + done.stderr


def test_no_counts_fail(tmp_path: Path) -> None:
    done = _check(MINS, "", tmp_path)
    assert done.returncode != 0, done.stdout + done.stderr


@pytest.mark.parametrize(
    "minimums",
    ["messkonzept|three\n", "messkonzept\n", "messkonzept|-1\n"],
    ids=["not-a-number", "no-minimum", "negative"],
)
def test_a_malformed_minimums_line_fails(tmp_path: Path, minimums: str) -> None:
    done = _check(minimums, "messkonzept|3\n", tmp_path)
    assert done.returncode != 0, done.stdout + done.stderr


def test_an_empty_minimums_file_fails(tmp_path: Path) -> None:
    """A check with nothing to check would always pass."""
    done = _check("# nothing\n", "messkonzept|3\n", tmp_path)
    assert done.returncode != 0, done.stdout + done.stderr


# --- restore_test.sh without the read secret, and when the bucket fails ----------------------


@needs_bash
@pytest.mark.parametrize("value", [None, ""], ids=["unset", "empty"])
def test_a_missing_read_secret_fails_clearly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    monkeypatch.delenv(SECRET, raising=False)
    env = {} if value is None else {SECRET: value}
    run = _run(tmp_path, env, stub_docker=True)
    assert run.code != 0, run.output
    assert SECRET in run.output, f"the message names the missing secret: {run.output!r}"
    assert not run.docker_calls, f"no container without the secret: {run.docker_calls}"


@needs_bash
def test_an_empty_listing_fails_clearly(tmp_path: Path, serve: Serve) -> None:
    link = serve(Bucket(objects={JUNK[0]: NOT_A_DUMP}))
    run = _run(tmp_path, {SECRET: link}, stub_docker=True)
    assert run.code != 0, run.output
    assert "nightly/" in run.output, f"says no dump was found under nightly/: {run.output!r}"
    assert TOKEN not in run.output
    assert not _left_files(run.workdir)


@needs_bash
def test_a_failed_listing_fails_without_the_link(tmp_path: Path, serve: Serve) -> None:
    bucket = Bucket(objects={LATEST: _dump({"messkonzept": 1})}, listing_status=500)
    run = _run(tmp_path, {SECRET: serve(bucket)}, stub_docker=True)
    assert run.code != 0, run.output
    assert TOKEN not in run.output, "the read link is a secret: never in the output"
    assert bucket.listed, "the script never asked for the listing"
    assert not _left_files(run.workdir)


class _ListingOnly(dict[str, bytes]):
    """Lists its names, but `in` is False, so every download answers 404."""

    def __contains__(self, key: object) -> bool:
        return False


@needs_bash
def test_a_failed_download_fails_without_the_link(tmp_path: Path, serve: Serve) -> None:
    bucket = Bucket(objects=_ListingOnly({LATEST: b""}))
    run = _run(tmp_path, {SECRET: serve(bucket)}, stub_docker=True)
    assert run.code != 0, run.output
    assert TOKEN not in run.output, "the read link is a secret: never in the output"
    assert not _left_files(run.workdir)
    assert bucket.listed, "the script never asked for the listing"
    assert LATEST in bucket.missed, "the script never tried to download the listed dump"


@needs_bash
def test_the_dump_is_downloaded_to_the_restore_dir_and_removed(
    tmp_path: Path, serve: Serve
) -> None:
    """The docker stub fails the restore and logs MKC_RESTORE_DIR's files when it is called."""
    bucket = Bucket(objects={LATEST: _dump({"messkonzept": 1})})
    run = _run(tmp_path, {SECRET: serve(bucket)}, stub_docker=True)
    assert run.code != 0, run.output
    assert bucket.fetched == [LATEST]
    seen = [c for c in run.docker_calls if c.startswith("in-restore-dir: ")]
    assert any(c.endswith(".sql.gz") for c in seen), (
        f"the dump was not in MKC_RESTORE_DIR while docker ran: {run.docker_calls}"
    )
    assert not _left_files(run.workdir), "the download is removed after a failed restore"
    assert TOKEN not in run.output


# --- restore_test.sh end to end (docker) -------------------------------------------------


@pytest.fixture(scope="module")
def good_run(tmp_path_factory: pytest.TempPathFactory, serve: Serve) -> Iterator[Run]:
    """One real run: the latest dump has every minimums table at its minimum + 2 rows."""
    if BASH is None:
        pytest.skip("no POSIX bash")
    tables = {table: minimum + 2 for table, minimum in _minimums().items()}
    bucket = Bucket(
        objects={
            OLDER[0]: NOT_A_DUMP,
            LATEST: _dump(tables),
            OLDER[1]: NOT_A_DUMP,
            JUNK[0]: NOT_A_DUMP,
            JUNK[1]: NOT_A_DUMP,
        }
    )
    link = serve(bucket)
    container = _container()
    run = _run(tmp_path_factory.mktemp("good"), {SECRET: link, "MKC_RESTORE_CONTAINER": container})
    run.docker_calls = [container]
    run.bucket = bucket
    yield run
    subprocess.run(["docker", "rm", "-f", container], capture_output=True, timeout=60)


@needs_bash
@needs_docker
def test_the_latest_dump_restores_and_passes(good_run: Run) -> None:
    assert good_run.code == 0, good_run.output
    assert good_run.bucket is not None
    assert good_run.bucket.fetched == [LATEST], "only the latest dump is downloaded"


@needs_bash
@needs_docker
def test_it_prints_the_object_name(good_run: Run) -> None:
    assert LATEST in good_run.output, "the latest object's name (with its UTC date)"
    for name in OLDER + JUNK:
        assert name not in good_run.output, f"picked or named another object: {name}"


@needs_bash
@needs_docker
def test_it_prints_each_checked_count(good_run: Run) -> None:
    for table, minimum in _minimums().items():
        line = re.compile(rf"^.*\b{re.escape(table)}\b\D*\b{minimum + 2}\b.*$", re.MULTILINE)
        assert line.search(good_run.output), f"no count line for {table}: {good_run.output!r}"


@needs_bash
@needs_docker
def test_it_prints_no_row_and_no_link(good_run: Run) -> None:
    assert SENTINEL not in good_run.output, "a row value reached the log (public repo)"
    assert TOKEN not in good_run.output, "the read link reached the log"


@needs_bash
@needs_docker
def test_the_download_and_the_container_are_gone(good_run: Run) -> None:
    assert not _left_files(good_run.workdir), _left_files(good_run.workdir)
    assert not _container_exists(good_run.docker_calls[0])


@needs_bash
@needs_docker
def test_a_dump_without_a_minimums_table_fails(tmp_path: Path, serve: Serve) -> None:
    minimums = _minimums()
    missing = sorted(minimums)[0]
    tables = {t: m + 1 for t, m in minimums.items() if t != missing}
    link = serve(Bucket(objects={LATEST: _dump(tables)}))
    container = _container()
    run = _run(tmp_path, {SECRET: link, "MKC_RESTORE_CONTAINER": container})
    assert run.code != 0, run.output
    assert missing in run.output, f"names the missing table {missing}: {run.output!r}"
    assert SENTINEL not in run.output and TOKEN not in run.output
    assert not _left_files(run.workdir)
    assert not _container_exists(container)


@needs_bash
@needs_docker
def test_a_broken_dump_fails_without_showing_the_row(tmp_path: Path, serve: Serve) -> None:
    """psql's error context quotes the bad value: the restore must not pass it on (G3)."""
    tables = {t: m + 1 for t, m in _minimums().items()}
    link = serve(Bucket(objects={LATEST: _dump(tables, bad_row=True)}))
    container = _container()
    run = _run(tmp_path, {SECRET: link, "MKC_RESTORE_CONTAINER": container})
    assert run.code != 0, run.output
    assert SENTINEL not in run.output, "a row value from psql's error reached the log"
    assert TOKEN not in run.output
    assert not _left_files(run.workdir)
    assert not _container_exists(container)
