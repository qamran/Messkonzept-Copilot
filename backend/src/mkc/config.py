"""Settings from environment variables (prefix MKC_)."""

import ipaddress
import re
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from mkc.harness.mode import HarnessMode

_PSYCOPG_SCHEME = "postgresql+psycopg://"
_BARE_SCHEMES = ("postgres://", "postgresql://")
_LOCAL_VITE = ["http://localhost:5173", "http://127.0.0.1:5173"]

OriginList = Annotated[list[str], NoDecode]
"""A list read from one comma-separated environment variable."""


class Settings(BaseSettings):
    """Runtime settings. Every field can be set with an MKC_<NAME> environment variable."""

    # env_ignore_empty: an empty variable (as in .env.example) means "use the default".
    model_config = SettingsConfigDict(env_prefix="MKC_", env_ignore_empty=True)

    commit: str = "dev"
    """Git commit of the running build; set by CI/CD."""

    worker_poll_seconds: float = 1.0
    """How long the worker waits between polls for work."""

    worker_heartbeat_file: str = ""
    """File the worker touches on start and every poll. Empty = off (the Helm chart sets it)."""

    worker_heartbeat_max_age_seconds: float = 30.0
    """`mkc-worker-health` fails when the heartbeat is older than this."""

    worker_lease_seconds: float = Field(default=120.0, gt=0)
    """How long a claimed run stays leased without a renewal (MKC-17, decision 57). A crashed
    worker's run is taken over after at most this long."""

    worker_lease_renew_seconds: float = Field(default=20.0, gt=0)
    """How often the lease thread renews the lease; three renewals must fit into a lease."""

    worker_db_backoff_max_seconds: float = Field(default=30.0, gt=0)
    """While the database is unreachable, the worker probes it after 1, 2, 4 … seconds, at
    most this long apart (MKC-17, decision 57)."""

    database_connect_timeout_seconds: int = Field(default=10, ge=1)
    """A connection attempt fails after this long, so a paused database does not hang the
    worker (MKC-17)."""

    database_url: str = Field(
        default=f"{_PSYCOPG_SCHEME}mkc:mkc@127.0.0.1:5433/mkc",
        validation_alias=AliasChoices("DATABASE_URL", "MKC_DATABASE_URL"),
    )
    """SQLAlchemy URL from DATABASE_URL. Defaults to the `docker compose up db` service."""

    clerk_issuer: str = ""
    """Clerk instance (Frontend API URL). Empty = auth not configured; protected routes give 503."""

    clerk_authorized_parties: OriginList = Field(default_factory=lambda: list(_LOCAL_VITE))
    """Origins allowed in a token's `azp` claim (comma-separated)."""

    cors_origins: OriginList = Field(default_factory=lambda: list(_LOCAL_VITE))
    """Browser origins allowed to call the API (comma-separated)."""

    cors_origin_regex: str = ""
    """Extra origins as one regular expression (full match). Used by CORS and by the token's
    `azp` check alike. Empty = off, as in production (decision 164: no Vercel previews since
    decision 163)."""

    backup_upload_url: SecretStr = SecretStr("")
    """Object Storage pre-authenticated request that can only write objects (decision 49).
    A secret: it is never logged. The object name is appended to it. Empty = backups fail."""

    backup_dir: str = "/tmp/backup"
    """Work directory for the dump before the upload (an emptyDir in the CronJob)."""

    backup_allow_http: bool = False
    """Allow a plain http upload link: only for the tests and the Compose smoke stub."""

    backup_stale_hours: float = 26.0
    """`/api/admin/backup-status` reports `stale` when the last good backup is older."""

    model_mode: Literal["live", "record", "replay"] = "replay"
    """`live` calls providers; `record` calls them and stores the replies; `replay` (default, so
    nothing spends money by accident) only reads stored replies and needs no API key."""

    models_file: str = ""
    """Role → model mapping and prices. Empty = the packaged `mkc/models/models.yaml`."""

    model_replay_dir: str = ""
    """Directory of recorded replies; required in `record` and `replay` mode."""

    harness_mode: HarnessMode = HarnessMode.FULL
    """Mode of new runs (`run.mode`): `full`, or `baseline`, the simple loop with checkpoints,
    tool cache, durable queue, idempotency and durable approvals off (MKC-20, decision 60).
    Each run keeps the mode it was created with."""

    item_max_steps: int = Field(default=12, ge=1)
    """Model calls one item may make before it fails with `step_limit` (MKC-15, decision 58)."""

    run_max_steps: int = Field(default=300, ge=1)
    """Model calls (stored turns) one run may make before it stops with `run_step_limit`."""

    run_max_wall_seconds: float = Field(default=7200.0, gt=0)
    """Seconds from the run's start (database clock) until it stops with `wall_time`."""

    run_max_cost_eur: Decimal = Field(default=Decimal("3.00"), gt=0)
    """EUR one run may spend (sum of its turns) before it stops with `cost_limit`."""

    tool_max_retries: int = Field(default=3, ge=0)
    """Failed calls of one tool an item may retry; one more fails it with `tool_retries`."""

    model_max_retries: int = Field(default=4, ge=0)
    """Retries of a model call after a transient error (429, 5xx, timeout); then the run stops
    with `model_unavailable`."""

    model_backoff_base_seconds: float = Field(default=2.0, gt=0)
    """First wait before a retry; it doubles per retry (or `Retry-After`, if longer)."""

    model_backoff_max_seconds: float = Field(default=60.0, gt=0)
    """The longest wait between two attempts of a model call."""

    turn_timeout_seconds: float = Field(default=180.0, gt=0)
    """Wall-clock deadline of one model call; after it the call counts as a timeout."""

    item_max_resumes: int = Field(default=3, ge=0)
    """Resumes of an item without a new stored turn; one more fails it with `resume_limit`."""

    turn_inline_max_bytes: int = Field(default=16384, ge=1)
    """A tool result whose JSON is larger is stored as a blob ref, not inline in the turn row
    (MKC-16.2, decision 56). Same default as `mkc.harness.checkpoint.INLINE_MAX_BYTES`."""

    openrouter_api_key: SecretStr = SecretStr("")
    """OpenRouter key (default route, data collection denied). A secret: never logged."""

    google_api_key: SecretStr = SecretStr("")
    """Gemini API key (free tier: public and synthetic input only). A secret."""

    anthropic_api_key: SecretStr = SecretStr("")
    """Anthropic API key. A secret."""

    meta_api_key: SecretStr = SecretStr("")
    """Meta API key (api.meta.ai, Muse models). A secret."""

    langfuse_public_key: str = ""
    """Langfuse project key (`pk-lf-...`). Empty: no Langfuse; `run_log` still records every
    traced event (MKC-19, decision 59)."""

    langfuse_secret_key: SecretStr = SecretStr("")
    """Langfuse secret key (`sk-lf-...`). A secret: never logged."""

    langfuse_base_url: str = "https://cloud.langfuse.com"
    """The Langfuse host of the project's region."""

    langfuse_environment: str = Field(default="development", pattern=r"^[a-z0-9_-]{1,40}$")
    """Langfuse `environment` of every trace (`production` on the VM)."""

    langfuse_timeout_seconds: int = Field(default=5, ge=1, le=60)
    """Timeout of one export to Langfuse; bounds `flush` after a run and on shutdown."""

    # --- MKC-21: operators and Supabase Storage (decision 63) ---

    operators_file: str = ""
    """The operator allow-list. Empty = `backend/data/operators.yaml` next to the source; the
    image sets `/app/data/operators.yaml` (and an empty value keeps it: `data_path`, MKC-537)."""

    storage_s3_endpoint: str = ""
    """Supabase Storage's S3 endpoint, `https://<project ref>.storage.supabase.co/storage/v1/s3`.
    All five storage settings set = PDFs and large turn results go to Storage; none set =
    a local run (PDFs in `backend/.cache/blobs`, turn results in the `blob` table)."""

    storage_s3_region: str = ""
    """The project's Storage region (`eu-west-1`)."""

    storage_bucket: str = ""
    """The private bucket (`mkc-storage`)."""

    storage_access_key_id: str = ""
    """The S3 access key id (key `mkc-backend`)."""

    storage_secret_access_key: SecretStr = SecretStr("")
    """The S3 secret access key. A secret: never logged."""

    # MKC-46 (lane C, decision layer): the decision backend and the Jev model on OpenRouter.
    decision_backend: Literal["llm", "jev"] = "llm"
    """Where yes/no and choice decisions come from: `llm` (default), structured output from a
    chat model; or `jev`, the decision model on OpenRouter (ADR 004, decision 68)."""

    decision_model: str = "~typesafe/jev-latest"
    """The decision model on OpenRouter, sent to `/api/v1/systemone` (MKC-46)."""

    # MKC-50 (lane D, RAG): the corpus sources file.
    corpus_sources_file: str = ""
    """The corpus sources file of `mkc corpus load`. Empty = `backend/data/corpus_sources.yaml`
    next to the source, or `/app/data/corpus_sources.yaml` in the image."""

    # MKC-23 (lane A): the DPI cap of `render_region` (decision 82).
    render_max_dpi: int = Field(default=300, ge=36, le=1200)
    """The highest DPI `render_region` renders at; a call above it is refused (`invalid_args`).
    300 dpi reads a diagram's small print; an A4 page at 300 dpi is about 8.7 megapixels."""

    # MKC-26 (lane A): diagram reading (decisions 91 and 92).
    render_max_pixels: int = Field(default=12_000_000, ge=10_000, le=50_000_000)
    """The largest bitmap `render_region` draws, in pixels (width times height); a call above
    it is refused (`invalid_args`) before anything is drawn. 12 MP holds an A4 page at 300 dpi
    (8.7 MP); the DPI cap alone would allow 139 MP at 1200 dpi (PR #225 finding 7)."""

    prompts_dir: str = ""
    """The versioned prompts (`read_diagram.v1.md`). Empty = `backend/prompts` next to the
    source; the image sets `/app/prompts` (the package is installed into the venv there; an
    empty value keeps it: `data_path`, MKC-537)."""

    # MKC-29 (lane A): the gold split file for the review screen's blind mode.
    gold_split_file: str = ""
    """The gold dev/test split. Empty = `backend/data/gold_split.yaml` next to the source; the
    image sets `/app/data/gold_split.yaml` (and an empty value keeps it: `data_path`, MKC-537)."""

    # MKC-37 (lane B): the advisor's data files (decision 109).
    rules_file: str = ""
    """The drafted rule rows. Empty = `backend/data/rules.yaml` next to the source; the image
    sets `/app/data/rules.yaml` (and an empty value keeps it: `data_path`, MKC-537)."""
    lbs_file: str = ""
    """The Codeliste file every reader uses, through `mkc.reference.lbs.lbs_path()` (MKC-523).
    Empty = `backend/data/lbs_structures.yaml` next to the source; the image sets
    `/app/data/lbs_structures.yaml` (and an empty value keeps it: `data_path`, MKC-537)."""

    # MKC-48 (lane C): the decision bands pinned per model id (decision 125).
    decision_bands_file: str = ""
    """The tuned decision bands. Empty = `backend/data/decision_bands.yaml` next to the
    source; the image sets `/app/data/decision_bands.yaml` (and an empty value keeps it:
    `data_path`, MKC-537)."""
    # MKC-51 (lane D, RAG): legal reasons and "ask why" (decision 128).
    rag_min_cosine: float = Field(default=0.4, ge=-1.0, le=1.0)
    """The cosine floor of a relevant passage: a retrieved chunk counts when the question
    names its paragraph or its cosine to the query reaches this (`mkc.rag.answer`). Below
    it, and unnamed, the answer is "not covered". MKC-365 (decision 337): 0.4, the E7 dev
    sweep's pick (0.3 to 0.6, ruling B6)."""
    # MKC-367 (lane D, RAG): the legal reasons' deadline (decision 135).
    legal_reasons_deadline_seconds: float = Field(default=6.0, gt=0)
    """One overall deadline for a recommendation's legal reasons: the query embedding and
    every guard decision together. On expiry, or when every worker of the bounded pool is
    busy, the recommendation comes back with `legal_reasons` `unavailable`."""
    # MKC-355 (lane C): the eval sets the disagreements form reads and writes (decision 149).
    eval_sets_dir: str = ""
    """The directory holding `e8/<set>.yaml`. Empty = the repo's `eval/` next to the source;
    the image's `/app/eval` (MKC-626) is read-only and not used here, so the form's API
    answers 503 "not available here" in production."""

    # MKC-43 (lane F): the public read-only demo (decisions 155 to 157).
    public_rate_limit_per_minute: int = Field(default=120, ge=1)
    """Requests one client may make to `/api/public/...` per minute, over all public routes
    together; the next one gets 429. One load of the demo page is three requests."""
    trusted_proxies: OriginList = Field(default_factory=list)
    """Addresses or CIDR ranges of the reverse proxies in front of the API, comma-separated.
    Only when the TCP peer is one of them is `X-Forwarded-For` read (from the right). Empty =
    the header is never read and the peer is the client."""
    demo_examples_file: str = ""
    """A stored examples file (`mkc demo build` writes one). When it is set and exists,
    `GET /api/public/examples` serves it as stored; otherwise the examples are computed."""
    demo_examples_cache_seconds: float = Field(default=300.0, ge=0)
    """How long one app keeps the computed demo examples before it computes them again."""

    # MKC-626: the eval folder (sets, candidates, committed reports) in the image too.
    eval_dir: str = ""
    """The eval folder (the repo's `eval/`). Empty = the repo folder next to the source; the
    image ships it at `/app/eval` and sets that (an empty value keeps it: `data_path`)."""

    @field_validator("trusted_proxies", mode="before")
    @classmethod
    def _split_proxies(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("trusted_proxies")
    @classmethod
    def _proxies_are_networks(cls, proxies: list[str]) -> list[str]:
        """A mistyped range stops the app at start instead of trusting nothing silently."""
        for proxy in proxies:
            try:
                ipaddress.ip_network(proxy, strict=False)
            except ValueError as error:
                raise ValueError(f"MKC_TRUSTED_PROXIES: {error}") from error
        return proxies

    # MKC-33 (lane H, safeguards): the cap on one reply's tool calls (decision 158).
    item_max_calls_per_reply: int = Field(default=8, ge=1)
    """Tool calls one model reply may run. A call beyond the cap is answered with a refusal
    and never runs; the refusals count as failed calls of their tool (`mkc.harness.loop`)."""
    # MKC-59 (lane D, RAG): the reranker behind a switch (decisions 225 and 226).
    rag_rerank: bool = True
    """Rerank the "ask why" candidates with one model call (role `rerank`, `mkc.rag.rerank`).
    On by default since MKC-365 (decision 338: the live E7 delta); `false` keeps the hybrid
    order with no rerank call."""
    rag_rerank_pool: int = Field(default=20, ge=1, le=20)
    """With the reranker on, the hybrid candidates it orders before the cut to k (at least k
    is taken; at most the retriever's `MAX_K`, 20)."""

    # MKC-35 (lane H, CI eval gate): the gate's cost cap (decision 220).
    eval_gate_max_eur: float = Field(default=0.5, gt=0)
    """EUR the eval gate's live path may spend (`mkc eval gate --max-eur`); no call starts
    once the spend reached it, and a reached cap fails the gate. CI never runs it live."""

    # MKC-54 (lane M, read-only MCP server): the per-session call limit (decision 223).
    mcp_max_calls_per_session: int = Field(default=200, ge=1)
    """Tool calls one MCP session (one `mkc mcp serve` process) may make, refused ones
    included. Every call past it is refused with a "call limit" tool error."""

    # MKC-595.14 (the "Models and prompts" page, decision 287): the LLM budget it shows.
    llm_budget_eur: float = Field(default=30.0, gt=0)
    """EUR the whole project may spend on model calls (design 11.3: EUR 20-30, the top of it);
    the page shows the spend so far against it. Display only: it stops no call."""

    @model_validator(mode="after")
    def _lease_outlives_renewals(self) -> "Settings":
        """A lease must survive two missed renewals, or a slow database loses it."""
        if self.worker_lease_renew_seconds * 3 > self.worker_lease_seconds:
            raise ValueError(
                "three renewals must fit into one lease: MKC_WORKER_LEASE_RENEW_SECONDS * 3 "
                "> MKC_WORKER_LEASE_SECONDS"
            )
        return self

    @model_validator(mode="after")
    def _backoff_cap_covers_the_base(self) -> "Settings":
        if self.model_backoff_max_seconds < self.model_backoff_base_seconds:
            raise ValueError(
                "MKC_MODEL_BACKOFF_MAX_SECONDS must be at least MKC_MODEL_BACKOFF_BASE_SECONDS"
            )
        return self

    @field_validator("clerk_authorized_parties", "cors_origins", mode="before")
    @classmethod
    def _split_commas(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("cors_origin_regex")
    @classmethod
    def _compiles(cls, pattern: str) -> str:
        """A broken pattern stops the app at start instead of failing per request."""
        try:
            re.compile(pattern)
        except re.error as error:
            raise ValueError(f"MKC_CORS_ORIGIN_REGEX is not a valid regex: {error}") from error
        return pattern

    @field_validator("clerk_issuer")
    @classmethod
    def _strip_trailing_slash(cls, issuer: str) -> str:
        return issuer.rstrip("/")

    @field_validator("database_url")
    @classmethod
    def _use_psycopg3(cls, url: str) -> str:
        """Map bare Postgres schemes (as Supabase hands them out) to the psycopg 3 driver."""
        for scheme in _BARE_SCHEMES:
            if url.startswith(scheme):
                return _PSYCOPG_SCHEME + url.removeprefix(scheme)
        return url


def get_settings() -> Settings:
    """Build settings from the current environment."""
    return Settings()


# --- MKC-537 (lane A): an empty or unset data path keeps the image's path (decision 267) ---

IMAGE_PATHS: dict[str, str] = {
    "MKC_OPERATORS_FILE": "/app/data/operators.yaml",
    "MKC_PROMPTS_DIR": "/app/prompts",
    "MKC_GOLD_SPLIT_FILE": "/app/data/gold_split.yaml",
    "MKC_RULES_FILE": "/app/data/rules.yaml",
    "MKC_LBS_FILE": "/app/data/lbs_structures.yaml",
    "MKC_DECISION_BANDS_FILE": "/app/data/decision_bands.yaml",
    "MKC_EVAL_DIR": "/app/eval",  # MKC-626
}
"""The paths the image ships these files at: the Dockerfile's `ENV` lines, kept equal by a
test. An empty value (from Compose's `env_file` or the pods' secret) replaces the image's
`ENV`, so the process must know them itself."""


def data_path(value: str, repo_default: Path, name: str) -> Path:
    """The path of one of the `IMAGE_PATHS` settings, decided here for all (MKC-537).

    A set value wins, also when nothing is there (an error when read, never a fallback;
    decision 237). An empty or unset value (`env_ignore_empty`: the same) gives the repo
    file or folder next to the source when it exists, else the image's path: in the image
    the package sits in the venv, where the repo default points to nothing."""
    if value:
        return Path(value)
    return repo_default if repo_default.exists() else Path(IMAGE_PATHS[name])
