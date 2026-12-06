"""Check a restored dump's row counts against the repo's minimums (MKC-60, decision 228).

    python scripts/check_restore_counts.py <minimums file>  < counts

The counts are `table|count` lines on stdin, as `scripts/row_counts.sql` prints them. For
every table in the minimums file (`table|minimum`, `#` comments and blank lines ignored) it
prints one line, `<table>: <count> rows (minimum <minimum>) ok|LOW|MISSING`. Tables that are
not in the minimums file are not printed: only the checked counts reach the log (the repo is
public; a count is not a row). No input line is echoed.

Exit 0: every listed table is there with at least its minimum. Exit 1: a table is below its
minimum or missing (a minimum of 0 still needs the table). Exit 2: a malformed or negative
minimum, an empty minimums file, no counts or a malformed count line.

Without an argument (the `docs` job runs every `scripts/check_*.py` that way) it only checks
the repo's own minimums file, `scripts/restore_minimums.txt`, and reads no stdin.
"""

import re
import sys
from pathlib import Path

MINIMUMS = Path(__file__).resolve().parent / "restore_minimums.txt"
TABLE = re.compile(r"[a-z_][a-z0-9_]*")


class Malformed(ValueError):
    pass


def _pairs(lines: list[str], what: str) -> dict[str, int]:
    found: dict[str, int] = {}
    for number, raw in enumerate(lines, 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split("|")]
        if len(parts) != 2 or not TABLE.fullmatch(parts[0]) or not parts[1].isdigit():
            # The line itself is not printed: a count line could carry anything.
            raise Malformed(f"{what} line {number} is not 'table|number'")
        found[parts[0]] = int(parts[1])
    return found


def read_minimums(path: Path) -> dict[str, int]:
    minimums = _pairs(path.read_text(encoding="utf-8").splitlines(), "minimums")
    if not minimums:
        raise Malformed("the minimums file lists no table: nothing would be checked")
    return minimums


def check(minimums: dict[str, int], counts: dict[str, int]) -> tuple[list[str], bool]:
    lines: list[str] = []
    ok = True
    for table, minimum in minimums.items():
        count = counts.get(table)
        if count is None:
            lines.append(f"{table}: MISSING (minimum {minimum}): the table was not restored")
            ok = False
        elif count < minimum:
            lines.append(f"{table}: {count} rows (minimum {minimum}) LOW")
            ok = False
        else:
            lines.append(f"{table}: {count} rows (minimum {minimum}) ok")
    return lines, ok


def main(argv: list[str]) -> int:
    try:
        if len(argv) < 2:
            read_minimums(MINIMUMS)
            print(f"{MINIMUMS.name}: ok")
            return 0
        minimums = read_minimums(Path(argv[1]))
        counts = _pairs(sys.stdin.read().splitlines(), "count")
        if not counts:
            raise Malformed("no counts on stdin: the restore printed no table")
    except Malformed as exc:
        print(f"restore counts: {exc}", file=sys.stderr)
        return 2
    lines, ok = check(minimums, counts)
    print("\n".join(lines))
    if not ok:
        print("restore counts: a table is missing or below its minimum", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
