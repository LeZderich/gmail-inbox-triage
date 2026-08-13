"""LM Studio adapter for local email classification."""

from email_classificator.adapters.lmstudio.classifier import (
    LmStudioClassifier,
    LmStudioEmailClassifier,
)

__all__ = [
    "LmStudioClassifier",
    "LmStudioEmailClassifier",
]
