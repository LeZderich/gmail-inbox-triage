"""Adapters: concrete implementations of domain interfaces."""

from gmail_inbox_triage.adapters.gmail.repository import GmailEmailRepository
from gmail_inbox_triage.adapters.gmail.label_manager import GmailLabelManager
from gmail_inbox_triage.adapters.llm.factory import build_email_classifier
from gmail_inbox_triage.adapters.lmstudio.classifier import LmStudioEmailClassifier
from gmail_inbox_triage.adapters.ollama.classifier import OllamaEmailClassifier

__all__ = [
    "GmailEmailRepository",
    "GmailLabelManager",
    "LmStudioEmailClassifier",
    "OllamaEmailClassifier",
    "build_email_classifier",
]
