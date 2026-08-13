"""Tests for shared LLM post-processing and classifier factory."""

from unittest.mock import MagicMock, patch

import pytest

from email_classificator.adapters.llm.factory import build_email_classifier
from email_classificator.adapters.llm.models import AgentAction
from email_classificator.adapters.llm.postprocess import (
    extract_json,
    parse_model_output,
    to_classification_result,
)
from email_classificator.adapters.llm.prompts import build_prompt
from email_classificator.adapters.lmstudio.classifier import LmStudioClassifier, LmStudioEmailClassifier
from email_classificator.adapters.ollama.classifier import OllamaEmailClassifier
from email_classificator.domain.models import Action, Email


def test_extract_json_strips_think_tags_and_markdown():
    raw = """<think>reasoning</think>
```json
{"category": "Invoices", "action": "keep", "confidence": 0.9, "reason": "ok"}
```
"""
    parsed = extract_json(raw)
    assert parsed is not None
    assert parsed["category"] == "Invoices"


def test_parse_model_output_keeps_attachments():
    raw = '{"category": null, "action": "delete", "confidence": 0.99, "reason": "newsletter"}'
    result = parse_model_output(raw, has_attachment=True, sender="news@example.com")
    assert result.action == AgentAction.KEEP
    assert "pièce jointe" in result.reason


def test_parse_model_output_rejects_hosting_from_wrong_sender():
    raw = '{"category": "Hosting", "action": "keep", "confidence": 0.9, "reason": "hosting"}'
    result = parse_model_output(raw, has_attachment=False, sender="promo@example.com")
    assert result.category == "Uncategorized"


def test_to_classification_result_maps_facture_subcategory():
    result = parse_model_output(
        '{"category": "Invoices", "subcategory": "Amazon", "action": "keep", "confidence": 0.95, "reason": "invoice"}',
        has_attachment=False,
        sender="billing@amazon.fr",
    )
    mapped = to_classification_result(result)
    assert mapped.action == Action.KEEP
    assert mapped.category is not None
    assert mapped.category.full_name() == "Invoices/Amazon"


def test_to_classification_result_maps_confidence():
    result = parse_model_output(
        '{"category": "Invoices", "action": "keep", "confidence": 0.87, "reason": "invoice"}',
        has_attachment=False,
        sender="billing@amazon.fr",
    )
    mapped = to_classification_result(result)
    assert mapped.confidence == 0.87


def test_factory_lmstudio():
    classifier = build_email_classifier("lmstudio")
    assert isinstance(classifier, LmStudioEmailClassifier)


def test_factory_ollama():
    classifier = build_email_classifier("ollama")
    assert isinstance(classifier, OllamaEmailClassifier)


def test_factory_unknown_provider():
    with pytest.raises(ValueError, match="Unknown CLASSIFIER_PROVIDER"):
        build_email_classifier("openai")


def test_lmstudio_chat_completions_roundtrip():
    payload = {
        "choices": [
            {
                "message": {
                    "content": (
                        '{"category": "Applications", "subcategory": null, '
                        '"action": "keep", "confidence": 0.88, "reason": "job application"}'
                    )
                }
            }
        ]
    }
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = payload
    response.raise_for_status = MagicMock()

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False
    mock_client.post.return_value = response

    with patch(
        "email_classificator.adapters.lmstudio.classifier.httpx.Client",
        return_value=mock_client,
    ):
        agent = LmStudioClassifier(retry_count=0, model="qwen/qwen3-14b")
        result = agent.classify(
            subject="Candidature développeur",
            snippet="Veuillez trouver mon CV",
            sender="jane@example.com",
        )

    assert result.action == AgentAction.KEEP
    assert result.category == "Applications"
    posted_url = mock_client.post.call_args.args[0]
    assert posted_url.endswith("/v1/chat/completions")
    posted_json = mock_client.post.call_args.kwargs["json"]
    assert posted_json["model"] == "qwen/qwen3-14b"
    assert posted_json["enable_thinking"] is False


def test_lmstudio_email_classifier_port():
    payload = {
        "choices": [
            {
                "message": {
                    "content": '{"category": "Work", "action": "keep", "confidence": 0.9, "reason": "example-work"}'
                }
            }
        ]
    }
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = payload
    response.raise_for_status = MagicMock()
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False
    mock_client.post.return_value = response

    email = Email(
        id="1",
        thread_id="t1",
        subject="Work convocation",
        sender="info@example-work.com",
        date="",
        snippet="Votre rendez-vous Work",
        body_plain="",
        has_attachments=False,
        label_ids=(),
    )
    with patch(
        "email_classificator.adapters.lmstudio.classifier.httpx.Client",
        return_value=mock_client,
    ):
        mapped = LmStudioEmailClassifier(retry_count=0).classify(email)
    assert mapped.action == Action.KEEP
    assert mapped.category is not None
    assert mapped.category.name == "Work"


def test_classifier_prompt_rejects_marketing_as_candidatures():
    prompt = build_prompt("From: x\nSubject: y\nSnippet: z", False, "fr")
    assert "Applications : UNIQUEMENT un vrai fil de recrutement" in prompt
    assert "NEWSLETTERS, PUBLICITÉS" in prompt
    assert "category null" in prompt
