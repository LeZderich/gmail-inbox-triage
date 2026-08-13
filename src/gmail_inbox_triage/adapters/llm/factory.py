"""Build the configured EmailClassifier (Ollama or LM Studio)."""

from gmail_inbox_triage.adapters.lmstudio import LmStudioEmailClassifier
from gmail_inbox_triage.adapters.ollama import OllamaEmailClassifier
from gmail_inbox_triage.config.settings import get_settings
from gmail_inbox_triage.domain.interfaces import EmailClassifier

SUPPORTED_PROVIDERS = ("lmstudio", "ollama")


def build_email_classifier(provider: str | None = None) -> EmailClassifier:
    """Return the EmailClassifier for CLASSIFIER_PROVIDER (lmstudio | ollama)."""
    chosen = (provider or get_settings().classifier_provider).strip().lower()
    if chosen == "lmstudio":
        return LmStudioEmailClassifier()
    if chosen == "ollama":
        return OllamaEmailClassifier()
    raise ValueError(
        f"Unknown CLASSIFIER_PROVIDER={chosen!r}. Expected one of: {', '.join(SUPPORTED_PROVIDERS)}."
    )
