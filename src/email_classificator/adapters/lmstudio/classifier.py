"""
ClassificationAgent using LM Studio's OpenAI-compatible local server.

Default model is qwen/qwen3-14b (8-bit instruct) — best JSON/French classifier
among the locally installed LM Studio models.
"""

import time
from typing import Any, Optional

import httpx

from email_classificator.adapters.llm.models import AgentClassificationResult
from email_classificator.adapters.llm.postprocess import parse_model_output, to_classification_result
from email_classificator.adapters.llm.prompts import build_prompt, email_text
from email_classificator.config.settings import get_settings
from email_classificator.domain.interfaces import EmailClassifier
from email_classificator.domain.models import ClassificationResult, Email


def _normalize_base_url(url: str) -> str:
    base = url.rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3]
    return base


class LmStudioClassifier:
    """ClassificationAgent via LM Studio /v1/chat/completions."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        retry_count: Optional[int] = None,
        retry_delay_seconds: Optional[float] = None,
        prompt_language: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        s = get_settings()
        self._base_url = _normalize_base_url(base_url or s.lmstudio_base_url)
        self._model = model or s.lmstudio_model
        self._timeout_seconds = timeout_seconds if timeout_seconds is not None else float(s.lmstudio_timeout)
        self._retry_count = retry_count if retry_count is not None else s.classifier_retry_count
        self._retry_delay_seconds = (
            retry_delay_seconds if retry_delay_seconds is not None else s.classifier_retry_delay_seconds
        )
        self._prompt_language = (prompt_language or s.classifier_prompt_language).lower()[:2]
        self._api_key = api_key if api_key is not None else s.lmstudio_api_key

    def classify(
        self,
        subject: str,
        snippet: str,
        has_attachment: bool = False,
        sender: Optional[str] = None,
    ) -> AgentClassificationResult:
        prompt = build_prompt(email_text(subject, snippet, sender), has_attachment, self._prompt_language)
        raw_text = self._complete(prompt)
        return parse_model_output(raw_text, has_attachment=has_attachment, sender=sender)

    def _complete(self, prompt: str) -> str:
        url = f"{self._base_url}/v1/chat/completions"
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
            "stream": False,
            # Qwen3 thinking mode adds <think> tokens; disable when the server supports it.
            "enable_thinking": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}

        last_error: Optional[Exception] = None
        for attempt in range(self._retry_count + 1):
            try:
                with httpx.Client(timeout=self._timeout_seconds) as client:
                    response = client.post(url, json=payload, headers=headers)
                    if response.status_code == 404:
                        raise RuntimeError(
                            f"LM Studio returned 404 for {url}. "
                            "Check: 1) the local server is running (lms server start, or enable it in the app). "
                            f"2) model '{self._model}' is installed (lms ls) and loadable."
                        ) from None
                    response.raise_for_status()
                    data = response.json()
                    choices = data.get("choices") or []
                    if not choices:
                        raise ValueError("Empty choices from LM Studio")
                    message = choices[0].get("message") or {}
                    raw_text = message.get("content") or ""
                    if not raw_text.strip():
                        raise ValueError("Empty response from LM Studio")
                    return raw_text
            except RuntimeError:
                raise
            except Exception as e:
                last_error = e
                if attempt < self._retry_count:
                    time.sleep(self._retry_delay_seconds)
                else:
                    raise RuntimeError(
                        f"LM Studio classification failed after {self._retry_count + 1} attempts"
                    ) from last_error
        raise RuntimeError("LM Studio classification failed") from last_error


class LmStudioEmailClassifier(EmailClassifier):
    """Port adapter: EmailClassifier backed by LM Studio."""

    def __init__(self, **kwargs: Any):
        self._agent = LmStudioClassifier(**kwargs)

    def classify(self, email: Email) -> ClassificationResult:
        agent_result = self._agent.classify(
            subject=email.subject or "",
            snippet=email.snippet or "",
            has_attachment=getattr(email, "has_attachment", email.has_attachments),
            sender=getattr(email, "sender", None) or "",
        )
        return to_classification_result(agent_result)
