"""
ClassificationAgent using a local Ollama server.

Reuses shared prompts and post-processing; only the HTTP transport is Ollama-specific.
"""

import os
import time
from typing import Any, Optional

import httpx

from email_classificator.adapters.llm.models import AgentClassificationResult
from email_classificator.adapters.llm.postprocess import parse_model_output, to_classification_result
from email_classificator.adapters.llm.prompts import build_prompt, email_text
from email_classificator.config.settings import get_settings
from email_classificator.domain.interfaces import EmailClassifier
from email_classificator.domain.models import ClassificationResult, Email


def _classification_settings() -> dict[str, Any]:
    s = get_settings()
    return {
        "ollama_base_url": s.ollama_base_url,
        "ollama_model": s.ollama_model,
        "ollama_timeout_seconds": float(s.ollama_timeout or 60),
        "ollama_retry_count": s.classifier_retry_count,
        "ollama_retry_delay_seconds": s.classifier_retry_delay_seconds,
        "prompt_language": s.classifier_prompt_language,
    }


class OllamaClassifier:
    """ClassificationAgent via the Ollama generate API."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        retry_count: Optional[int] = None,
        retry_delay_seconds: Optional[float] = None,
        prompt_language: Optional[str] = None,
    ):
        _s = _classification_settings()
        self._base_url = (base_url or _s["ollama_base_url"]).rstrip("/")
        self._model = model or _s["ollama_model"]
        self._timeout_seconds = timeout_seconds if timeout_seconds is not None else _s["ollama_timeout_seconds"]
        self._retry_count = retry_count if retry_count is not None else _s["ollama_retry_count"]
        self._retry_delay_seconds = (
            retry_delay_seconds if retry_delay_seconds is not None else _s["ollama_retry_delay_seconds"]
        )
        self._prompt_language = (prompt_language or _s["prompt_language"]).lower()[:2]

    def classify(
        self,
        subject: str,
        snippet: str,
        has_attachment: bool = False,
        sender: Optional[str] = None,
    ) -> AgentClassificationResult:
        return self._classify_impl(
            email_body=email_text(subject, snippet, sender),
            has_attachment=has_attachment,
            sender=sender,
        )

    def _classify_impl(
        self,
        email_body: str,
        has_attachment: bool,
        sender: Optional[str] = None,
    ) -> AgentClassificationResult:
        prompt = build_prompt(email_body, has_attachment, self._prompt_language)
        url = f"{self._base_url}/api/generate"
        payload: dict[str, Any] = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
        }

        last_error: Optional[Exception] = None
        raw_text = ""
        for attempt in range(self._retry_count + 1):
            try:
                with httpx.Client(timeout=self._timeout_seconds) as client:
                    response = client.post(url, json=payload)
                    if response.status_code == 404:
                        raise RuntimeError(
                            f"Ollama returned 404 for {url}. "
                            f"Check: 1) Ollama is running (e.g. 'ollama serve' or start the app). "
                            f"2) Model '{self._model}' exists (run 'ollama pull {self._model}' or 'ollama list' and set OLLAMA_MODEL in .env)."
                        ) from None
                    response.raise_for_status()
                    data = response.json()
                    raw_text = data.get("response", "")
                    if not raw_text:
                        raise ValueError("Empty response from Ollama")
                    break
            except RuntimeError:
                raise
            except Exception as e:
                last_error = e
                if attempt < self._retry_count:
                    time.sleep(self._retry_delay_seconds)
                else:
                    raise RuntimeError(
                        f"Ollama classification failed after {self._retry_count + 1} attempts"
                    ) from last_error

        return parse_model_output(raw_text, has_attachment=has_attachment, sender=sender)


class OllamaEmailClassifier(EmailClassifier):
    """Port adapter: EmailClassifier backed by Ollama."""

    def __init__(self, **kwargs: Any):
        self._agent = OllamaClassifier(**kwargs)

    def classify(self, email: Email) -> ClassificationResult:
        agent_result = self._agent.classify(
            subject=email.subject or "",
            snippet=email.snippet or "",
            has_attachment=getattr(email, "has_attachment", email.has_attachments),
            sender=getattr(email, "sender", None) or "",
        )
        return to_classification_result(agent_result)
