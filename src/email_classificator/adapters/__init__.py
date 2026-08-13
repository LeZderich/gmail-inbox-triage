"""Adapters: concrete implementations of domain interfaces."""

from email_classificator.adapters.gmail.repository import GmailEmailRepository
from email_classificator.adapters.gmail.label_manager import GmailLabelManager
from email_classificator.adapters.llm.factory import build_email_classifier
from email_classificator.adapters.lmstudio.classifier import LmStudioEmailClassifier
from email_classificator.adapters.ollama.classifier import OllamaEmailClassifier

__all__ = [
    "GmailEmailRepository",
    "GmailLabelManager",
    "LmStudioEmailClassifier",
    "OllamaEmailClassifier",
    "build_email_classifier",
]
