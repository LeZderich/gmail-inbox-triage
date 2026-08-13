"""DeletionGuardianAgent : empêche toute suppression dangereuse (corbeille uniquement si critères stricts)."""

import logging
from typing import Optional

from email_classificator.domain.deletion_guardian import (
    CRITICAL_CATEGORIES,
    DeletionGuardianInput,
    DeletionGuardianResult,
    FinalAction,
    is_critical_category,
)
from email_classificator.domain.heuristic_models import FilterStatus

logger = logging.getLogger(__name__)


class DeletionGuardianAgent:
    """
    Agent déterministe (sans IA) qui décide si un email peut aller en corbeille.

    Corbeille autorisée uniquement si TOUTES les conditions sont remplies :
    - action == "delete"
    - confidence >= 0.9
    - status != protected
    - pas de pièce jointe
    - pas de thread (thread_message_count == 1)
    - pas de catégorie critique

    Sinon : archive + label approprié.
    """

    # Seuil de confiance minimal pour autoriser la corbeille
    TRASH_CONFIDENCE_THRESHOLD: float = 0.9

    def __init__(
        self,
        confidence_threshold: float = TRASH_CONFIDENCE_THRESHOLD,
        critical_categories: Optional[frozenset[str]] = None,
    ):
        self._confidence_threshold = confidence_threshold
        self._critical_categories = critical_categories if critical_categories is not None else CRITICAL_CATEGORIES

    def evaluate(self, input_data: DeletionGuardianInput) -> DeletionGuardianResult:
        """
        Évalue si l'email peut aller en corbeille. Log détaillé de chaque critère.
        """
        email_id = input_data.email_id
        block_reasons: list[str] = []

        logger.info(
            "DeletionGuardianAgent.evaluate start | email_id=%s | action=%s | confidence=%.2f | status=%s | "
            "has_attachments=%s | thread_message_count=%s | category=%s",
            email_id,
            input_data.action,
            input_data.confidence,
            input_data.status.value,
            input_data.has_attachments,
            input_data.thread_message_count,
            input_data.category,
        )

        # 1. action == delete
        if input_data.action != "delete":
            reason = f"action is '{input_data.action}', not 'delete'"
            block_reasons.append(reason)
            logger.debug("DeletionGuardianAgent | email_id=%s | BLOCK: %s", email_id, reason)

        # 2. confidence >= seuil
        if input_data.confidence < self._confidence_threshold:
            reason = f"confidence %.2f < threshold %.2f" % (
                input_data.confidence,
                self._confidence_threshold,
            )
            block_reasons.append(reason)
            logger.debug("DeletionGuardianAgent | email_id=%s | BLOCK: %s", email_id, reason)

        # 3. status != protected
        if input_data.status == FilterStatus.PROTECTED:
            reason = "status is protected"
            block_reasons.append(reason)
            logger.debug("DeletionGuardianAgent | email_id=%s | BLOCK: %s", email_id, reason)

        # 4. pas de pièce jointe
        if input_data.has_attachments:
            reason = "has attachments"
            block_reasons.append(reason)
            logger.debug("DeletionGuardianAgent | email_id=%s | BLOCK: %s", email_id, reason)

        # 5. pas de thread (un seul message dans le fil)
        if input_data.thread_message_count > 1:
            reason = f"thread has {input_data.thread_message_count} messages (not single message)"
            block_reasons.append(reason)
            logger.debug("DeletionGuardianAgent | email_id=%s | BLOCK: %s", email_id, reason)

        # 6. pas de catégorie critique
        if is_critical_category(input_data.category, self._critical_categories):
            reason = f"critical category: {input_data.category!r}"
            block_reasons.append(reason)
            logger.debug("DeletionGuardianAgent | email_id=%s | BLOCK: %s", email_id, reason)

        allowed_to_trash = len(block_reasons) == 0

        if allowed_to_trash:
            logger.info(
                "DeletionGuardianAgent | email_id=%s | DECISION: TRASH (all conditions passed)",
                email_id,
            )
            return DeletionGuardianResult(
                email_id=email_id,
                final_action=FinalAction.TRASH,
                suggested_label=None,
                block_reasons=[],
            )

        # Sinon : archive + label approprié
        suggested_label = input_data.category if input_data.category else "Guardian-Archived"
        logger.info(
            "DeletionGuardianAgent | email_id=%s | DECISION: ARCHIVE | suggested_label=%s | block_reasons=%s",
            email_id,
            suggested_label,
            block_reasons,
        )
        return DeletionGuardianResult(
            email_id=email_id,
            final_action=FinalAction.ARCHIVE,
            suggested_label=suggested_label,
            block_reasons=block_reasons,
        )
