"""Application settings (env + defaults)."""

import os
from functools import lru_cache
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def _env_csv(name: str, default: str) -> list[str]:
    raw = os.getenv(name, default)
    return [part.strip() for part in raw.split(",") if part.strip()]


# Example keep-list for a public repo. Override with FIXED_CATEGORIES in .env
# (comma-separated) so a personal mailbox is never committed.
# Unknown categories are trash. Parent/child labels are allowed when the
# parent is in this list (e.g. Invoices/Acme).
FIXED_CATEGORIES = _env_csv(
    "FIXED_CATEGORIES",
    "Invoices,Applications,Government,Hosting,Work,Finance",
)

# Category -> substring that must appear in the sender address.
DOMAIN_STRICT_CATEGORIES = {
    "Hosting": "example-host",
    "Work": "example-work",
}

# Pipeline: default query to fetch only inbox (Gmail)
DEFAULT_INBOX_QUERY = "in:inbox -in:trash"

# Best local LM Studio instruct model for JSON classification (8-bit Qwen3 14B).
DEFAULT_LMSTUDIO_MODEL = "qwen/qwen3-14b"


def _env_int(name: str, default: str) -> int:
    return int(os.getenv(name, default))


def _env_float(name: str, default: str) -> float:
    return float(os.getenv(name, default))


@lru_cache(maxsize=1)
def get_settings() -> "Settings":
    """Return singleton settings (env-loaded)."""
    prompt_language = os.getenv("EMAIL_CLASSIFIER_PROMPT_LANGUAGE", "fr").lower()[:2]
    return Settings(
        google_credentials_path=os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json"),
        google_token_path=os.getenv("GOOGLE_TOKEN_PATH", "token.json"),
        classifier_provider=os.getenv("CLASSIFIER_PROVIDER", "lmstudio").strip().lower(),
        # Short OLLAMA_* names win; EMAIL_CLASSIFIER_OLLAMA_* are deprecated aliases.
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", os.getenv("EMAIL_CLASSIFIER_OLLAMA_BASE_URL", "http://localhost:11434")),
        ollama_model=os.getenv("OLLAMA_MODEL", os.getenv("EMAIL_CLASSIFIER_OLLAMA_MODEL", "mistral")),
        ollama_timeout=_env_int("OLLAMA_TIMEOUT", os.getenv("EMAIL_CLASSIFIER_OLLAMA_TIMEOUT_SECONDS", "120")),
        lmstudio_base_url=os.getenv("LMSTUDIO_BASE_URL", "http://localhost:1234"),
        lmstudio_model=os.getenv("LMSTUDIO_MODEL", DEFAULT_LMSTUDIO_MODEL),
        lmstudio_timeout=_env_int("LMSTUDIO_TIMEOUT", "120"),
        lmstudio_api_key=os.getenv("LMSTUDIO_API_KEY", "lm-studio"),
        # Historical OLLAMA_* names; used by both LM Studio and Ollama adapters.
        classifier_retry_count=_env_int("EMAIL_CLASSIFIER_OLLAMA_RETRY_COUNT", "3"),
        classifier_retry_delay_seconds=_env_float("EMAIL_CLASSIFIER_OLLAMA_RETRY_DELAY_SECONDS", "2"),
        classifier_prompt_language=prompt_language if prompt_language in ("fr", "en") else "fr",
        batch_size=_env_int("BATCH_SIZE", "50"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
    )


@lru_cache(maxsize=1)
def get_pipeline_settings() -> "PipelineSettings":
    """Return singleton pipeline settings (env-loaded)."""
    return PipelineSettings(
        dry_run=os.getenv("PIPELINE_DRY_RUN", "false").lower() in ("1", "true", "yes"),
        checkpoint_path=os.getenv("PIPELINE_CHECKPOINT_PATH", ".checkpoint.json"),
        batch_size=int(os.getenv("PIPELINE_BATCH_SIZE", os.getenv("BATCH_SIZE", "50"))),
        log_level=os.getenv("PIPELINE_LOG_LEVEL", os.getenv("LOG_LEVEL", "INFO")),
        inbox_query=os.getenv("PIPELINE_INBOX_QUERY", DEFAULT_INBOX_QUERY),
    )


class PipelineSettings:
    """Configuration centralisée du pipeline (one-shot, dry-run, checkpoint, logs)."""

    def __init__(
        self,
        *,
        dry_run: bool = False,
        checkpoint_path: str = ".checkpoint.json",
        batch_size: int = 50,
        log_level: str = "INFO",
        inbox_query: str = DEFAULT_INBOX_QUERY,
    ):
        self.dry_run = dry_run
        self.checkpoint_path = Path(checkpoint_path)
        self.batch_size = batch_size
        self.log_level = log_level
        self.inbox_query = inbox_query


class Settings:
    """Immutable settings container."""

    def __init__(
        self,
        *,
        google_credentials_path: str,
        google_token_path: str,
        classifier_provider: str,
        ollama_base_url: str,
        ollama_model: str,
        ollama_timeout: int,
        lmstudio_base_url: str,
        lmstudio_model: str,
        lmstudio_timeout: int,
        lmstudio_api_key: str,
        classifier_retry_count: int,
        classifier_retry_delay_seconds: float,
        classifier_prompt_language: str,
        batch_size: int,
        log_level: str,
    ):
        self.google_credentials_path = Path(google_credentials_path)
        self.google_token_path = Path(google_token_path)
        self.classifier_provider = classifier_provider
        self.ollama_base_url = ollama_base_url.rstrip("/")
        self.ollama_model = ollama_model
        self.ollama_timeout = ollama_timeout
        self.lmstudio_base_url = lmstudio_base_url.rstrip("/")
        self.lmstudio_model = lmstudio_model
        self.lmstudio_timeout = lmstudio_timeout
        self.lmstudio_api_key = lmstudio_api_key
        self.classifier_retry_count = classifier_retry_count
        self.classifier_retry_delay_seconds = classifier_retry_delay_seconds
        self.classifier_prompt_language = classifier_prompt_language
        self.batch_size = batch_size
        self.log_level = log_level
