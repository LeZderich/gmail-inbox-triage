"""Parse LLM output and apply shared business rules."""

import json
import re
from typing import Any, Optional

from email_classificator.adapters.llm.models import AgentAction, AgentClassificationResult
from email_classificator.config.settings import FIXED_CATEGORIES
from email_classificator.domain.models import Action, Category, ClassificationResult

DOMAIN_STRICT_CATEGORIES: dict[str, str] = {
    "Hosting": "example-host",
    "Work": "example-work",
}


def extract_json(raw: str) -> Optional[dict[str, Any]]:
    """Extract a JSON object from model text (markdown, prefixes, suffixes)."""
    raw = raw.strip()
    if "```" in raw:
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw)
        if match:
            raw = match.group(1).strip()
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        raw = raw[start : end + 1]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def normalize_raw_response(raw: dict[str, Any]) -> AgentClassificationResult:
    category = (raw.get("category") or "").strip() or "Uncategorized"
    subcategory = raw.get("subcategory")
    if subcategory is not None:
        subcategory = str(subcategory).strip() or None
    action_str = (raw.get("action") or "keep").strip().lower()
    action_map = {
        "keep": AgentAction.KEEP,
        "archive": AgentAction.ARCHIVE,
        "delete": AgentAction.DELETE,
    }
    action = action_map.get(action_str, AgentAction.KEEP)
    try:
        confidence = float(raw.get("confidence", 0.5))
    except (TypeError, ValueError):
        confidence = 0.5
    confidence = max(0.0, min(1.0, confidence))
    reason = (raw.get("reason") or "No reason provided.").strip() or "No reason provided."
    return AgentClassificationResult(
        category=category,
        subcategory=subcategory,
        action=action,
        confidence=confidence,
        reason=reason,
    )


def apply_strict_rules(
    has_attachment: bool,
    result: AgentClassificationResult,
) -> AgentClassificationResult:
    if result.action != AgentAction.DELETE:
        return result

    if has_attachment:
        return AgentClassificationResult(
            category=result.category,
            subcategory=result.subcategory,
            action=AgentAction.KEEP,
            confidence=result.confidence,
            reason=f"{result.reason} [Règle: pièce jointe → conservé]",
        )

    category_lower = result.category.lower()
    is_critical = any(
        fix.lower() in category_lower or category_lower in fix.lower()
        for fix in FIXED_CATEGORIES
    ) or category_lower in ("army", "applications", "invoices")
    if is_critical:
        return AgentClassificationResult(
            category=result.category,
            subcategory=result.subcategory,
            action=AgentAction.KEEP,
            confidence=result.confidence,
            reason=f"{result.reason} [Règle: catégorie critique → conservé]",
        )

    return result


def apply_domain_strictness(
    result: AgentClassificationResult,
    sender: Optional[str],
) -> AgentClassificationResult:
    if not sender or result.category not in DOMAIN_STRICT_CATEGORIES:
        return result
    required = DOMAIN_STRICT_CATEGORIES[result.category].lower()
    if required in sender.lower():
        return result
    return AgentClassificationResult(
        category="Uncategorized",
        subcategory=None,
        action=result.action,
        confidence=result.confidence,
        reason=f"{result.reason} [Corrigé: expéditeur ne correspond pas à {result.category}]",
    )


def parse_model_output(
    raw_text: str,
    *,
    has_attachment: bool,
    sender: Optional[str] = None,
) -> AgentClassificationResult:
    parsed = extract_json(raw_text)
    if not parsed:
        result = AgentClassificationResult(
            category="Uncategorized",
            subcategory=None,
            action=AgentAction.KEEP,
            confidence=0.0,
            reason="Réponse modèle invalide ; conservé par défaut.",
        )
    else:
        result = normalize_raw_response(parsed)
    result = apply_strict_rules(has_attachment, result)
    return apply_domain_strictness(result, sender)


def to_classification_result(agent_result: AgentClassificationResult) -> ClassificationResult:
    action = Action.TRASH if agent_result.action == AgentAction.DELETE else Action.KEEP
    category: Optional[Category] = None
    if agent_result.category:
        if agent_result.subcategory:
            category = Category(name=agent_result.subcategory, parent=agent_result.category)
        else:
            category = Category(name=agent_result.category)
    return ClassificationResult(
        action=action,
        category=category,
        reason=agent_result.reason,
        confidence=agent_result.confidence,
    )
