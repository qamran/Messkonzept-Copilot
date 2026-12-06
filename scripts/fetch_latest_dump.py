"""Download the latest nightly dump with the read link (MKC-60, decision 228).

    MKC_BACKUP_READ_URL=<link> python scripts/fetch_latest_dump.py <folder>

The link is an Oracle Object Storage pre-authenticated request for the prefix `nightly/`
that permits object reads and object listing; like the upload link it ends in `/o/`
(decision 49). It is read from the environment only, never from argv, and never printed:
every message names only the HTTP status or the error's type.

1. Lists the objects: `GET <link>?prefix=nightly/&limit=1000`, then `&start=<nextStartWith>`
   while the answer has a `nextStartWith` (Oracle's ListObjects pagination).
2. Takes the greatest name of the form `nightly/mkc-<YYYYMMDD>T<HHMMSS>Z.sql.gz` (the name
   `mkc-backup` writes); any other name is ignored and never printed (the write-only upload
   link can add objects under any name).
3. Downloads `GET <link><name>` to `<folder>/<file name>`; a partial file is removed.

stdout: the local path. stderr: the object name (its UTC stamp is the dump's date).
Exit 0: downloaded; 1: no link, a failed request or no dump.
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlencode

SECRET = "MKC_BACKUP_READ_URL"
PREFIX = "nightly/"
DUMP = re.compile(r"nightly/mkc-\d{8}T\d{6}Z\.sql\.gz")
PAGE_LIMIT = 1000
MAX_PAGES = 50
TIMEOUT_SECONDS = 120
CHUNK = 1024 * 1024


class Failed(Exception):
    pass


def _get(url: str, what: str) -> urllib.request.addinfourl:
    try:
        return urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS)
    except urllib.error.HTTPError as exc:
        raise Failed(f"{what} failed: HTTP {exc.code}") from None
    except (urllib.error.URLError, OSError) as exc:
        # The reason can name the URL; only its type is printed.
        reason = getattr(exc, "reason", exc)
        raise Failed(f"{what} failed: {type(reason).__name__}") from None


def list_names(link: str) -> list[str]:
    names: list[str] = []
    start: str | None = None
    for _ in range(MAX_PAGES):
        query = {"prefix": PREFIX, "limit": str(PAGE_LIMIT)} | ({"start": start} if start else {})
        with _get(f"{link}?{urlencode(query)}", "listing nightly/") as answer:
            try:
                body = json.load(answer)
            except ValueError:
                raise Failed("listing nightly/ failed: the answer is not JSON") from None
        objects = body.get("objects") if isinstance(body, dict) else None
        if not isinstance(objects, list):
            raise Failed("listing nightly/ failed: the answer has no 'objects' list")
        names += [
            o["name"] for o in objects if isinstance(o, dict) and isinstance(o.get("name"), str)
        ]
        following = body.get("nextStartWith")
        if not following or following == start:
            return names
        start = str(following)
    raise Failed(f"listing nightly/ failed: more than {MAX_PAGES} pages")


def latest(names: list[str]) -> str:
    dumps = [name for name in names if DUMP.fullmatch(name)]
    if not dumps:
        raise Failed("no dump named nightly/mkc-<UTC time>.sql.gz found under nightly/")
    return max(dumps)


def download(link: str, name: str, folder: Path) -> Path:
    target = folder / name.rsplit("/", 1)[1]
    try:
        url = link + quote(name, safe="/")
        with _get(url, f"download of {name}") as answer, target.open("wb") as out:
            while chunk := answer.read(CHUNK):
                out.write(chunk)
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return target


def main(argv: list[str]) -> int:
    link = os.environ.get(SECRET, "").strip()
    if not link:
        print(
            f"{SECRET} is not set: the restore test needs the read link (runbook)", file=sys.stderr
        )
        return 1
    if len(argv) != 2:
        print("usage: fetch_latest_dump.py <folder>", file=sys.stderr)
        return 2
    if not link.endswith("/o/"):
        print(f"{SECRET} must end in '/o/' (the bucket's object path)", file=sys.stderr)
        return 1
    folder = Path(argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    try:
        name = latest(list_names(link))
        print(f"latest dump: {name}", file=sys.stderr)
        path = download(link, name, folder)
    except Failed as exc:
        print(exc, file=sys.stderr)
        return 1
    except Exception as exc:  # any other error's text can quote the link
        print(f"reading the bucket failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    print(path.as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
