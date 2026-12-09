"""Check the container files against the MKC-8 rules.

- `backend/Dockerfile` is multi-stage, pins every base image by digest, runs as a
  numeric non-root user, takes the build argument `MKC_COMMIT` and sets it as env,
  and uses exec-form commands (so SIGTERM reaches the process).
- MKC-11.2: the runtime stage installs `postgresql-client-17` (pg_dump for `mkc-backup`).
- MKC-492/494: the runtime stage (the stage `FROM ... AS runtime`, up to the next `FROM`) takes
  Debian's security updates. One `RUN` (continuation lines joined as Docker joins them: the
  backslash and newline go, a continuation line keeps its indent, MKC-507; the shell's comment,
  an unquoted `#` that starts a word, ends it; no other unquoted shell control text than `&&`:
  `||`, `|`, `;`, `&`, `(`, `)`, a backtick or `$(`, MKC-507 G-18) holds, among its
  `&&`-separated commands and in
  this order: `apt-get update`, an upgrade, the
  `postgresql-client-17` install, and `rm -rf /var/lib/apt/lists/*`. MKC-497: the upgrade is
  `apt-get` (its words shell-unquoted first; long options in any case; `-o X`, `-oX`, `-o=X`,
  `--option X`, `--option=X` are settings) whose sub-command (the first word that is not an
  option or an option's value) is
  `upgrade`, `dist-upgrade` or `full-upgrade`, with the word `-y`, none of `--dry-run`, `-s`,
  `--simulate`, `--just-print`, `--no-act`, `--recon`, `-d`, `--download-only`, `--print-uris`,
  `--assume-no`, `--no-download`, `--trivial-only`, `-h`, `--help`, `-v`, `--version` (also with
  `=value`), `--download` (any sense or value), `--fix-missing`, `-m`, `--ignore-missing`
  (G-20), or any of them behind apt's sense prefix (any word, also an empty one, and a dash:
  `--with-`, `--yes-`, `--true-`, `--no-`, `---`; `--yes-s`, `---s`, MKC-507), no cluster of short
  flags (`-qs`), and no `-o`/`--option` setting of `APT::Get::`
  `Simulate`, `Download-Only`, `Assume-No`, `Trivial-Only`, `Download`, `Print-URIs` or
  `Fix-Missing` (any value).
  MKC-507: the upgrade may start with plain `NAME=value` assignments, optionally through `env`
  and more assignments (`DEBIAN_FRONTEND=noninteractive apt-get upgrade -y`); an `env` option
  (`-i`, `-u`, `--`) or an `APT_CONFIG` assignment fails. The other steps take no prefix.
  MKC-507 (G-11, G-21): an `ENV`, `ARG` or `RUN` of the runtime stage that names `APT_CONFIG`
  (read after the shell's quote removal) fails.
  An upgrade only inside one quoted `echo` argument fails (an escaped `\"` inside double quotes
  can still hide it: a known limit, design row 213 (4)); an upgrade in a `RUN` of its own, an
  upgrade in the builder only,
  `apt-get install -y upgrade`, or a Dockerfile without the `AS runtime` marker fails.
- MKC-497: the runtime stage is the Dockerfile's last stage (no `FROM` after it, indented or not):
  the last stage is the image that is built, scanned and pushed.
- `backend/.dockerignore` keeps `.env*`, `.venv`, caches and tests out of the build context.
- `compose.yaml` has the services db, api, worker and frontend, and is the only Compose file.
- MKC-626: `COPY --from=eval` is the named build context `eval` (the repo's eval/), not an
  image. Every build of the backend image names it: each build-push step of ci.yml with
  `context: backend` has `build-contexts: eval=eval`, compose.yaml's api build has
  `additional_contexts` with `eval: ./eval`, and scripts/kind_smoke.sh's `docker build` has
  `--build-context eval=eval`.
- `frontend/Dockerfile` pins its base images by digest and runs as non-root;
  `frontend/.dockerignore` keeps `.env*` and `node_modules` out.

Standard library only (CI runs it with bare python3).

Usage: python scripts/check_containers.py  (exit code 0 = ok, 1 = problems)
"""

import re
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DOCKERFILE = Path("backend/Dockerfile")
BACKEND_DOCKERIGNORE = Path("backend/.dockerignore")
FRONTEND_DOCKERFILE = Path("frontend/Dockerfile")
FRONTEND_DOCKERIGNORE = Path("frontend/.dockerignore")
COMPOSE = Path("compose.yaml")
OLD_COMPOSE = ["docker-compose.yml", "docker-compose.yaml", "compose.yml"]
SERVICES = ["db", "api", "worker", "frontend"]

FROM = re.compile(r"^FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+\S+)?\s*$", re.I | re.M)
PINNED = re.compile(r"@sha256:[0-9a-f]{64}$")
COPY_FROM_IMAGE = re.compile(r"^COPY\s+--from=(\S+)", re.I | re.M)
# MKC-626: named build contexts every build passes (`--build-context eval=eval`), not images.
NAMED_CONTEXTS = {"eval"}
USER = re.compile(r"^USER\s+(\S+)\s*$", re.I | re.M)
SHELL_FORM = re.compile(r"^(CMD|ENTRYPOINT)\s+[^\[\s]", re.I | re.M)
RUNTIME_FROM = re.compile(r"^FROM\s+.*\s+AS\s+runtime\s*$", re.I | re.M)
# MKC-497: apt-get's flags that make an upgrade simulate, download or print only, or stop it
# (`--help` and `--version` print and exit). Matched by the name before any `=`.
SIMULATE_FLAGS = {"--dry-run", "-s", "--simulate", "--just-print", "--no-act", "--recon",
                  "-d", "--download-only", "--print-uris", "--assume-no", "--no-download",
                  "--trivial-only", "-h", "--help", "-v", "--version",
                  # MKC-507 (G-20): the `download` option itself (any sense, any value) and
                  # `--fix-missing` / `-m` / `--ignore-missing`, which with no download make the
                  # upgrade a silent no-op. Fail closed.
                  "--download", "--fix-missing", "-m", "--ignore-missing"}
# apt-get options that take the next word as their value (`-o X`, `--option X`).
VALUE_OPTIONS = {"-o", "--option", "-c", "--config-file", "-t", "--target-release",
                 "--default-release", "-a", "--host-architecture"}
# A `-o` setting that can make the run install nothing, refused whatever its value.
NO_INSTALL_SETTINGS = {"apt::get::simulate", "apt::get::download-only", "apt::get::assume-no",
                       "apt::get::trivial-only", "apt::get::download", "apt::get::print-uris",
                       "apt::get::fix-missing"}
UPGRADES = {"upgrade", "dist-upgrade", "full-upgrade"}
# MKC-507: a plain shell assignment `NAME=value` before the upgrade (or after `env`).
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# MKC-507 (G-11): an ENV, ARG or RUN instruction (in any case) that names APT_CONFIG.
APT_CONFIG_LINE = re.compile(r"^(?i:ENV|ARG|RUN)\s.*\bAPT_CONFIG\b", re.M)


def _runtime_stage(text: str) -> str | None:
    """The text of the stage `FROM ... AS runtime`, up to the next FROM (None if missing)."""
    start = RUNTIME_FROM.search(text)
    if not start:
        return None
    rest = text[start.end():]
    following = re.search(r"^FROM\s", rest, re.I | re.M)
    return rest[:following.start()] if following else rest


def _stage_after_runtime(text: str) -> bool:
    """True when a FROM line follows the `FROM ... AS runtime` line (MKC-497)."""
    start = RUNTIME_FROM.search(text)
    return bool(start and re.search(r"^FROM\s", text[start.end():], re.I | re.M))


def _join_continuations(text: str) -> str:
    """Join continuation lines as Docker does (MKC-507, G-10): the backslash (and any blanks
    after it) and the newline go and nothing is added. `_lines` keeps a continuation line's
    leading whitespace, so an indented next line starts a new word and `--simu\\` + `late` is
    `--simulate`."""
    return re.sub(r"\\[ \t]*\n", "", text)


def _without_shell_comment(command: str) -> str:
    """The text before the shell's comment, if any (MKC-507, item 3).

    After the join a `RUN` is one shell line, so a `#` that starts a word (at the start or after
    a blank or an operator) outside quotes hides everything after it: `apt-get update # x \\`
    then `&& apt-get upgrade -y` runs only the update. A `#` inside quotes, inside a word or
    after a backslash is not a comment; an escaped blank or quote is part of a word (`a\\ #b`).
    """
    quote = ""
    escaped = False
    word_start = True
    for index, char in enumerate(command):
        if escaped:
            escaped = False
            word_start = False  # an escaped character is part of a word (`a\ #b`)
        elif quote:
            if char == quote:
                quote = ""
            elif char == "\\" and quote == '"':
                escaped = True
        elif char == "\\":
            escaped = True
            word_start = False
        elif char in "\"'":
            quote = char
            word_start = False
        elif char == "#" and word_start:
            return command[:index]
        else:
            word_start = char in " \t;&|()<>"
    return command


def _shell_control(command: str) -> bool:
    """True when the command holds unquoted shell control text other than `&&` (MKC-507, G-18).

    `||`, `|`, `;`, a single `&`, `(`, `)`, a backtick and `$(` can skip, background or hide a
    command (`A=1|| apt-get upgrade -y`, `apt-get upgrade -y || true`, a comment inside a
    backtick). Single-quoted text and escaped characters are plain; inside double quotes a
    backtick and `$(` still run (G-22). Redirections stay accepted, `2>&1` too; `&>` is `&`.

    G-23: operators are read as they stand in the raw text, in one pass. A quote, a quoted
    character, a backslash and the character it escapes each become a plain `x`, so they keep
    the characters around them apart: `&""&`, `&\\ &` and `>'f'&1` hold a single `&`. Two `&`
    are `&&` only when adjacent, and `[n]>&n` / `[n]<&n` only when its characters are. G-24: a
    redirection between two `&` keeps them apart too, so `&>&1&` holds two single `&`.
    """
    seen: list[str] = []
    quote = ""
    escaped = False
    for index, char in enumerate(command):
        if escaped:
            escaped = False
            seen.append("x")
        elif quote == "'":
            quote = "" if char == "'" else quote
            seen.append("x")
        elif quote == '"':
            if char == '"':
                quote = ""
            elif char == "\\":
                escaped = True
            seen.append("`" if char == "`" or command.startswith("$(", index) else "x")
        elif char == "\\":
            escaped = True
            seen.append("x")
        elif char in "\"'":
            quote = char
            seen.append("x")
        else:
            seen.append(char)
    # A redirection becomes a space, so it keeps an `&` on each side apart (G-24).
    text = re.sub(r"\d*[<>]&\d+", " ", "".join(seen)).replace("&&", "")
    return any(c in text for c in "|;&()`")


def _run_commands(stage: str) -> list[list[list[str]]]:
    """Each RUN of a stage as its `&&`-separated commands, each command as its words.

    A RUN with shell control text other than `&&` (G-18) is left out: it can't be the apt RUN.
    """
    runs = re.findall(r"^RUN\s+(.*)$", _join_continuations(stage), re.I | re.M)
    commands = [_without_shell_comment(run) for run in runs]
    return [[cmd.split() for cmd in run.split("&&")] for run in commands
            if not _shell_control(run)]


def _apt_options(words: list[str]) -> tuple[str | None, list[str], list[str]]:
    """apt-get's sub-command (None if there is none), its `-o` settings and its other flags."""
    command: str | None = None
    settings: list[str] = []
    flags: list[str] = []
    rest = iter(words[1:])
    for word in rest:
        # apt matches long options without regard to case (PR #504 review, F3).
        name = word.lower() if word.startswith("--") else word
        if name in VALUE_OPTIONS:
            value = next(rest, "")
            if name in ("-o", "--option"):
                settings.append(value)
        elif name.startswith("--option="):
            settings.append(word[len("--option="):])
        elif name.startswith("-o"):
            # `-oX` and apt-get's own synopsis spelling `-o=X` (F1).
            settings.append(word[2:].removeprefix("="))
        elif name.startswith("-"):
            flags.append(name)
        elif command is None:
            command = word
    return command, settings, flags


def _apt_subcommand(words: list[str]) -> str | None:
    """The first word after `apt-get` that is neither an option nor an option's value."""
    return _apt_options(words)[0]


def _refused_flag(flag: str) -> bool:
    """A no-install flag (`--simulate`, `--simulate=true`), or a cluster of short flags.

    A cluster (`-qs`, `-yd`) may hide a simulate or download-only letter, so any single-dash
    word of more than one letter is refused (also the harmless `-qq`, `-tstable`).
    """
    name = flag.split("=", 1)[0]
    if name in SIMULATE_FLAGS or (not name.startswith("--") and len(name) > 2):
        return True
    # MKC-507 (G-6, G-7): apt reads `--<sense>-<option>` as the option set on or off, and the
    # option may be a short letter (`--yes-s` is `-s`). The sense is whatever comes before the
    # first dash (`with`, `enable`, `yes`, `true`, `on`, `1`, ... and the negating `no`,
    # `without`, `disable`, `false`, `off`, `0`), so any word there on a refused flag is
    # refused, the negating ones too (`--no-simulate`): fail closed. The word may be empty
    # (G-19): apt skips to the first dash after `--`, so `---s` is `-s`.
    prefix = re.match(r"--[^-]*-(.+)$", name)
    return bool(prefix) and bool({f"--{prefix[1]}", f"-{prefix[1]}"} & SIMULATE_FLAGS)


def _without_env_prefix(words: list[str]) -> list[str] | None:
    """The command after its environment prefix (MKC-507, item 4; G-8, G-9), None if refused.

    The prefix is plain `NAME=value` assignments, then optionally `env` and more plain
    assignments (`DEBIAN_FRONTEND=noninteractive apt-get ...`, `env A=1 apt-get ...`). An `env`
    option (`-i`, `-u`, `--`) is not an assignment, so it is left as the command's first word
    and the upgrade fails. `APT_CONFIG` points apt at another config file, so it is refused.
    """
    def after_assignments(index: int) -> int:
        while index < len(words) and ASSIGNMENT.match(words[index]):
            index += 1
        return index

    end = after_assignments(0)
    if words[end:end + 1] == ["env"]:
        end = after_assignments(end + 1)
    names = {word.split("=", 1)[0] for word in words[:end]}
    return None if "APT_CONFIG" in names else words[end:]


def _is_upgrade(words: list[str]) -> bool:
    """A real `apt-get upgrade`/`dist-upgrade`/`full-upgrade -y` run (MKC-497).

    The sub-command counts, not any word `upgrade` (`apt-get install -y upgrade` fails); a
    flag or `-o` setting that only simulates or downloads fails. The words are shell-unquoted
    first, as apt gets them (`'-s'`, `"--simulate"`, `\\-s` are `-s`; F2); an unbalanced quote
    fails.
    """
    try:
        words = _without_env_prefix(shlex.split(" ".join(words)))
    except ValueError:
        return False
    if words is None or words[:1] != ["apt-get"] or "-y" not in words:
        return False
    command, settings, flags = _apt_options(words)
    keys = {setting.split("=", 1)[0].lower() for setting in settings}
    return (command in UPGRADES and not keys & NO_INSTALL_SETTINGS
            and not any(_refused_flag(flag) for flag in flags))


def _apt_run_ok(commands: list[list[str]]) -> bool:
    """update, upgrade, the postgresql-client-17 install and the lists' removal, in order.

    A piece with a quote left open means the `&&` split cut through a quoted string
    (`echo "x && apt-get upgrade -y"`), so that RUN is not read as the apt RUN.
    """
    if any(" ".join(words).count(q) % 2 for words in commands for q in "\"'"):
        return False
    steps = [
        lambda w: w[:2] == ["apt-get", "update"],
        _is_upgrade,
        lambda w: w[:2] == ["apt-get", "install"] and "postgresql-client-17" in w,
        lambda w: w == ["rm", "-rf", "/var/lib/apt/lists/*"],
    ]
    index = 0
    for words in commands:
        if index < len(steps) and steps[index](words):
            index += 1
    return index == len(steps)


def _lines(text: str) -> str:
    """The non-comment lines, as Docker's parser reads them.

    An instruction's first line loses its leading whitespace: Docker ignores it there, so an
    indented `FROM` is still a stage (MKC-497, PR #504 review note 1). A continuation line (the
    line before ends with a backslash) keeps it, as Docker does (MKC-507, G-10), and a blank
    one is dropped. A comment line is dropped everywhere, also between continuation lines.
    """
    kept: list[str] = []
    continued = False
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#") or (continued and not stripped):
            continue
        kept.append(line if continued else stripped)
        continued = re.search(r"\\[ \t]*$", line) is not None
    return "\n".join(kept)


def _base_problems(rel: str, text: str, min_stages: int) -> list[str]:
    found: list[str] = []
    images = FROM.findall(text)
    stage_names = set(re.findall(r"^FROM\s+.*\s+AS\s+(\S+)\s*$", text, re.I | re.M))
    if len(images) < min_stages:
        found.append(f"{rel}: needs a multi-stage build ({min_stages}+ FROM lines)")
    for image in images + COPY_FROM_IMAGE.findall(text):
        if image in stage_names or image in NAMED_CONTEXTS:
            continue
        if not PINNED.search(image):
            found.append(f"{rel}: image '{image}' is not pinned by digest")
    users = USER.findall(text)
    if not users:
        found.append(f"{rel}: no USER; the image must not run as root")
    elif not re.fullmatch(r"[1-9]\d*(:\d+)?", users[-1]):
        found.append(f"{rel}: last USER '{users[-1]}' must be a numeric non-root uid")
    if SHELL_FORM.search(text):
        found.append(f"{rel}: CMD/ENTRYPOINT must use exec form ([\"...\"])")
    return found


def _ignore_problems(rel: str, path: Path, required: list[str]) -> list[str]:
    if not path.is_file():
        return [f"{rel}: file missing"]
    entries = {line.strip().rstrip("/") for line in path.read_text(encoding="utf-8").splitlines()}
    return [f"{rel}: must ignore '{entry}'" for entry in required if entry not in entries]


def backend_problems(root: Path) -> list[str]:
    rel = BACKEND_DOCKERFILE.as_posix()
    path = root / BACKEND_DOCKERFILE
    if not path.is_file():
        return [f"{rel}: file missing"]
    text = _lines(path.read_text(encoding="utf-8"))
    found = _base_problems(rel, text, min_stages=2)
    if not re.search(r"^ARG\s+MKC_COMMIT\b", text, re.M):
        found.append(f"{rel}: needs 'ARG MKC_COMMIT'")
    if not re.search(r"^ENV\s+.*\bMKC_COMMIT=\$\{?MKC_COMMIT\}?", text, re.M):
        found.append(f"{rel}: needs 'ENV MKC_COMMIT=${{MKC_COMMIT}}'")
    # MKC-11.2: mkc-backup runs pg_dump; it must match the server's major version
    # (Supabase runs Postgres 17), and only the client package, without recommends.
    runtime = _runtime_stage(text)
    if runtime is None:
        found.append(f"{rel}: no stage 'AS runtime'; the runtime stage must install "
                     "postgresql-client-17 and run the apt upgrade")
    elif not re.search(r"apt-get install\b[^\n]*--no-install-recommends[^\n]*"
                       r"\bpostgresql-client-17\b", _join_continuations(runtime)):
        found.append(f"{rel}: the runtime stage must install postgresql-client-17 "
                     "(apt-get install --no-install-recommends) for mkc-backup")
    # MKC-497: no `target` is set, so the last stage is the image that is built and scanned;
    # a stage after runtime would escape the rules below and the cache filter.
    if runtime is not None and _stage_after_runtime(text):
        found.append(f"{rel}: the runtime stage must be the last stage (the built image); "
                     "a FROM follows 'AS runtime'")
    # MKC-492: the pinned base image lags Debian's security fixes (OpenSSL 3.5.9 with High
    # CVEs fixed in 3.5.10); the runtime stage takes them, so grype's scan can pass.
    # MKC-494: update, upgrade and install in one RUN, in that order, before the lists go.
    if runtime is not None and not any(_apt_run_ok(cmds) for cmds in _run_commands(runtime)):
        found.append(f"{rel}: the runtime stage needs one RUN with 'apt-get update', then "
                     "'apt-get upgrade -y' (a real run: no simulate or download-only flag), "
                     "then the postgresql-client-17 install, then 'rm -rf /var/lib/apt/lists/*' "
                     "(Debian's security updates, before the image is scanned)")
    # MKC-507 (G-11): APT_CONFIG points apt at another config file, which can make the upgrade
    # simulate; any ENV, ARG or RUN of the runtime stage that names it fails (fail closed).
    # G-21: read after the shell's quote removal (quotes and backslashes dropped), so
    # `APT_'CONFIG'` and `APT_\CONFIG` are the name too.
    unquoted = re.sub(r"[\\'\"]", "", _join_continuations(runtime or ""))
    if runtime is not None and APT_CONFIG_LINE.search(unquoted):
        found.append(f"{rel}: the runtime stage must not set APT_CONFIG (ENV, ARG, export or an "
                     "assignment in a RUN): another apt config can make the upgrade simulate")
    found += _ignore_problems(
        BACKEND_DOCKERIGNORE.as_posix(),
        root / BACKEND_DOCKERIGNORE,
        [".env", ".env.*", ".venv", "tests", "**/__pycache__", ".pytest_cache", ".mypy_cache"],
    )
    return found


def frontend_problems(root: Path) -> list[str]:
    rel = FRONTEND_DOCKERFILE.as_posix()
    path = root / FRONTEND_DOCKERFILE
    if not path.is_file():
        return [f"{rel}: file missing"]
    found = _base_problems(rel, _lines(path.read_text(encoding="utf-8")), min_stages=2)
    found += _ignore_problems(
        FRONTEND_DOCKERIGNORE.as_posix(),
        root / FRONTEND_DOCKERIGNORE,
        [".env", ".env.*", "node_modules", "dist"],
    )
    return found


def compose_problems(root: Path) -> list[str]:
    found = [f"{old}: replaced by {COMPOSE}; keep one Compose file" for old in OLD_COMPOSE
             if (root / old).exists()]
    path = root / COMPOSE
    if not path.is_file():
        return [*found, f"{COMPOSE}: file missing"]
    text = path.read_text(encoding="utf-8")
    block = re.search(r"^services:\s*\n((?:[ \t].*\n|\s*\n)*)", text + "\n", re.M)
    services = set(re.findall(r"^  ([\w-]+):", block.group(1), re.M)) if block else set()
    found += [f"{COMPOSE}: service '{s}' missing" for s in SERVICES if s not in services]
    return found


def eval_context_problems(root: Path) -> list[str]:
    """MKC-626: every build of the backend image names the build context `eval`."""
    found: list[str] = []
    ci = root / ".github/workflows/ci.yml"
    if ci.is_file():
        steps = re.split(r"\n\s*- (?=uses:|name:)", ci.read_text(encoding="utf-8"))
        builds = [s for s in steps if "docker/build-push-action@" in s and "context: backend" in s]
        for step in builds:
            if not re.search(r"^\s+build-contexts:\s*eval=eval\s*$", step, re.M):
                found.append(".github/workflows/ci.yml: a backend build-push step needs "
                             "'build-contexts: eval=eval'")
    compose = root / "compose.yaml"
    if compose.is_file():
        text = compose.read_text(encoding="utf-8")
        if not re.search(r"^\s+additional_contexts:\s*\n\s+eval:\s*\./eval\s*$", text, re.M):
            found.append("compose.yaml: the api build needs additional_contexts 'eval: ./eval'")
    kind = root / "scripts/kind_smoke.sh"
    if kind.is_file():
        builds = [line for line in kind.read_text(encoding="utf-8").splitlines()
                  if re.match(r"\s*docker build\b", line)]
        if not builds or any("--build-context eval=eval" not in line for line in builds):
            found.append("scripts/kind_smoke.sh: docker build needs '--build-context eval=eval'")
    return found


def problems(root: Path = ROOT) -> list[str]:
    return (backend_problems(root) + frontend_problems(root) + compose_problems(root)
            + eval_context_problems(root))


if __name__ == "__main__":
    found = problems()
    for p in found:
        print(p)
    sys.exit(1 if found else 0)
