"""Settings, read from the environment with demo-friendly defaults."""
import os


class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL", "postgresql+asyncpg://postgres:@/kitsune?host=/tmp/pgdata"
    )
    secret_key: str = os.getenv("SECRET_KEY", "dev-only-secret-change-me")
    token_ttl_seconds: int = int(os.getenv("TOKEN_TTL_SECONDS", str(60 * 60 * 24 * 7)))
    media_dir: str = os.getenv("MEDIA_DIR", str(os.path.join(os.path.dirname(__file__), "..", "..", "data", "art")))
    cors_origins: list[str] = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    # concurrency knobs, surfaced on /api/health so the load test can prove them
    db_pool_size: int = int(os.getenv("DB_POOL_SIZE", "10"))
    db_max_overflow: int = int(os.getenv("DB_MAX_OVERFLOW", "10"))
    ws_queue_size: int = int(os.getenv("WS_QUEUE_SIZE", "64"))
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))

    # --- Ask Kitsune (the AI assistant) -------------------------------------
    # Free tiers only, no card. The key lives in an environment variable, never
    # in the repo and never in the browser bundle.
    #
    # Two OpenAI-compatible providers are supported and only one is used at a
    # time, chosen by ASSISTANT_PROVIDER. OpenRouter is the default; Groq is
    # there because it needs no credit card either and is a one-variable swap.
    assistant_provider: str = os.getenv("ASSISTANT_PROVIDER", "openrouter").lower()
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    openrouter_base_url: str = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_base_url: str = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
    groq_model: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    # `openrouter/free` is OpenRouter's own router: it picks an available free
    # model for the request. Every entry it can choose is free, so no request
    # can ever be billed. For Groq this would be a concrete model id instead.
    assistant_model: str = os.getenv("ASSISTANT_MODEL", "openrouter/free")
    # How long a provider gets to produce its first token before we give up and
    # move on. This is what keeps a slow free route from holding the page: the
    # answer streams from whoever starts talking first.
    assistant_first_token_ms: int = int(os.getenv("ASSISTANT_FIRST_TOKEN_MS", "1500"))
    # OpenRouter's free allowance is 50 requests a day while the account holds no
    # credit (more once it does). We stop at 40 so a busy day cannot turn into
    # provider errors, and Groq's own free 100/day still fits under this number.
    assistant_daily_limit: int = int(os.getenv("ASSISTANT_DAILY_LIMIT", "40"))
    # One browser may ask this often; cached answers do not count against it.
    assistant_per_minute: int = int(os.getenv("ASSISTANT_PER_MINUTE", "4"))
    # Providers that need a key we do not have yet. Empty means the provider is
    # simply absent from the chain; giving the app a key is a config change.
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    github_models_token: str = os.getenv("GITHUB_MODELS_TOKEN", "")
    github_model: str = os.getenv("GITHUB_MODEL", "openai/gpt-4o-mini")
    cerebras_api_key: str = os.getenv("CEREBRAS_API_KEY", "")
    cerebras_model: str = os.getenv("CEREBRAS_MODEL", "llama-3.3-70b")
    cloudflare_ai_token: str = os.getenv("CLOUDFLARE_AI_TOKEN", "")
    cloudflare_ai_base_url: str = os.getenv("CLOUDFLARE_AI_BASE_URL", "")
    cloudflare_model: str = os.getenv("CLOUDFLARE_MODEL", "@cf/meta/llama-3.1-8b-instruct")
    assistant_cache_days: int = int(os.getenv("ASSISTANT_CACHE_DAYS", "7"))

    # --- Leads from the landing page ----------------------------------------
    # A public form writes here, so the write path is rate limited per IP and
    # never fails loudly at the visitor. Reading needs a bearer token that lives
    # only in the service environment; with no token set, reads are closed.
    leads_token: str = os.getenv("LEADS_TOKEN", "")
    leads_per_minute: int = int(os.getenv("LEADS_PER_MINUTE", "6"))


settings = Settings()
