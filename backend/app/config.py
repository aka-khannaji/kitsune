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


settings = Settings()
