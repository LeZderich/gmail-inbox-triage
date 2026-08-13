"""LM Studio adapter for local email classification."""

from gmail_inbox_triage.adapters.lmstudio.classifier import (
    LmStudioClassifier,
    LmStudioEmailClassifier,
)

__all__ = [
    "LmStudioClassifier",
    "LmStudioEmailClassifier",
]
