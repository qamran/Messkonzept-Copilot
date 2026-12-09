# Backend image (MKC-8): one image for the API (default command) and the worker (`mkc-worker`).
# Build from the repo root, with eval/ as a second context (MKC-626):
#   docker build --build-context eval=eval --build-arg MKC_COMMIT=$(git rev-parse HEAD) \
#     -t mkc-backend backend
# Base images are pinned by their multi-arch index digest (amd64 + arm64).

# --- builder: install the locked dependencies and the mkc package into /app/.venv
FROM python:3.12-slim-trixie@sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b AS builder

COPY --from=ghcr.io/astral-sh/uv:0.12.18@sha256:3adc3706091ce7c2fe595e669628caedd6d951551b92b258b7e7dbe06d9440bc /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /src

# Dependencies first, so a code change does not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Then the package itself, installed (not editable): create_app reads version("mkc").
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

# --- runtime: only the venv and the migrations, as a non-root user
FROM python:3.12-slim-trixie@sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b AS runtime

# pg_dump for mkc-backup (MKC-11.2): the client only, the same major version as the server
# (Supabase runs Postgres 17; pg_dump refuses newer servers).
# MKC-492: `apt-get upgrade -y` takes Debian's security updates, which the pinned base image
# lags (OpenSSL 3.5.9 with High CVEs fixed in 3.5.10); the image scan fails without them.
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends postgresql-client-17 \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system --gid 10001 mkc \
    && useradd --system --uid 10001 --gid mkc --no-create-home --shell /usr/sbin/nologin mkc

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
# For `alembic upgrade head` from the same image (later deploy tickets).
COPY alembic.ini ./
COPY migrations ./migrations
# The operator allow-list (MKC-21): the package is installed into the venv, so it is found
# through MKC_OPERATORS_FILE, not next to the source.
COPY data/operators.yaml ./data/operators.yaml
COPY data/corpus_sources.yaml ./data/corpus_sources.yaml
# The versioned prompts (MKC-26), found through MKC_PROMPTS_DIR like the operator list.
COPY prompts ./prompts
# The gold split (MKC-29): the review screen's blind mode, through MKC_GOLD_SPLIT_FILE.
COPY data/gold_split.yaml ./data/gold_split.yaml
# The advisor's drafted rule rows and the Codeliste (MKC-37), through MKC_RULES_FILE and MKC_LBS_FILE.
COPY data/rules.yaml ./data/rules.yaml
COPY data/lbs_structures.yaml ./data/lbs_structures.yaml
# The decision bands pinned per model id (MKC-48), through MKC_DECISION_BANDS_FILE.
COPY data/decision_bands.yaml ./data/decision_bands.yaml
# The eval folder (MKC-626): the sets, the candidate files and the committed reports, for
# the eval Job and the Models page, through MKC_EVAL_DIR. eval/ is outside backend/, so the
# build gets it as the named context `eval`; a build without it fails here.
COPY --from=eval . ./eval

ENV MKC_OPERATORS_FILE=/app/data/operators.yaml
ENV MKC_PROMPTS_DIR=/app/prompts
ENV MKC_GOLD_SPLIT_FILE=/app/data/gold_split.yaml
ENV MKC_RULES_FILE=/app/data/rules.yaml
ENV MKC_LBS_FILE=/app/data/lbs_structures.yaml
ENV MKC_DECISION_BANDS_FILE=/app/data/decision_bands.yaml
ENV MKC_EVAL_DIR=/app/eval
ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

USER 10001:10001
EXPOSE 8000

# Last, so a new commit only changes this layer.
ARG MKC_COMMIT=dev
ENV MKC_COMMIT=${MKC_COMMIT}

# Exec form: SIGTERM goes straight to uvicorn (or to mkc-worker when overridden).
CMD ["uvicorn", "mkc.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
