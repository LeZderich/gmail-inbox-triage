"""
Orchestrateur du pipeline de traitement des emails.

Pipeline : Fetch → HeuristicFilter → AI Classification → DeletionGuardian → LabelManager
- One-shot : exécution jusqu'à Inbox = 0
- Mode dry-run configurable
- Checkpoint après chaque lot
- Logs structurés et exploitables
"""

import json
import logging
from pathlib import Path
from typing import Any, Optional

from email_classificator.domain.deletion_guardian import DeletionGuardianInput, FinalAction
from email_classificator.domain.heuristic_models import (
    EmailFilterInput,
    FilterStatus,
)
from email_classificator.application.deletion_guardian_agent import DeletionGuardianAgent
from email_classificator.application.heuristic_filter_agent import HeuristicFilterAgent
from email_classificator.domain.interfaces import (
    EmailClassifier,
    EmailRepository,
    LabelManager,
)
from email_classificator.domain.models import Action, EmailSummary
from email_classificator.config.settings import FIXED_CATEGORIES

logger = logging.getLogger("email_classificator.pipeline")


def _is_allowed_label(label_name: str) -> bool:
    """True for FIXED_CATEGORIES and Parent/child when Parent is fixed."""
    if not label_name:
        return False
    if label_name in FIXED_CATEGORIES:
        return True
    parent, sep, rest = label_name.partition("/")
    return bool(sep) and bool(rest) and parent in FIXED_CATEGORIES


class PipelineCheckpoint:
    """État sauvegardé du pipeline (reprise / audit)."""

    def __init__(
        self,
        *,
        processed_count: int = 0,
        next_page_token: Optional[str] = None,
        stats: Optional[dict[str, int]] = None,
    ):
        self.processed_count = processed_count
        self.next_page_token = next_page_token
        self.stats = stats or {
            "fetched": 0,
            "protected": 0,
            "needs_ai": 0,
            "trashed": 0,
            "labeled": 0,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "processed_count": self.processed_count,
            "next_page_token": self.next_page_token,
            "stats": self.stats,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PipelineCheckpoint":
        return cls(
            processed_count=data.get("processed_count", 0),
            next_page_token=data.get("next_page_token"),
            stats=data.get("stats"),
        )


class EmailProcessingPipeline:
    """
    Orchestrateur : coordonne Fetch, HeuristicFilter, AI Classification, DeletionGuardian, LabelManager.

    Contraintes :
    - One-shot : traite jusqu'à ce que la boîte de réception soit vide (Inbox = 0).
    - Dry-run : aucun move_to_trash ni add_label si activé.
    - Checkpoint : sauvegarde l'état après chaque lot.
    - Logs : logger dédié "email_classificator.pipeline" avec étapes claires.
    """

    def __init__(
        self,
        *,
        repository: EmailRepository,
        heuristic_filter: HeuristicFilterAgent,
        classifier: EmailClassifier,
        deletion_guardian: DeletionGuardianAgent,
        label_manager: LabelManager,
        dry_run: bool = False,
        checkpoint_path: Optional[Path | str] = ".checkpoint.json",
        batch_size: int = 50,
        inbox_query: str = "in:inbox -in:trash",
        skip_checkpoint: bool = False,
    ):
        self._repository = repository
        self._heuristic_filter = heuristic_filter
        self._classifier = classifier
        self._deletion_guardian = deletion_guardian
        self._label_manager = label_manager
        self._dry_run = dry_run
        self._checkpoint_path = Path(checkpoint_path) if checkpoint_path else None
        self._batch_size = batch_size
        self._inbox_query = inbox_query
        self._skip_checkpoint = skip_checkpoint
        self._checkpoint = PipelineCheckpoint()

    @property
    def checkpoint(self) -> PipelineCheckpoint:
        return self._checkpoint

    def run_until_inbox_empty(self) -> PipelineCheckpoint:
        """
        Exécution one-shot : traite les emails par lots jusqu'à ce qu'il n'y en ait plus dans l'Inbox.
        Sauvegarde un checkpoint après chaque lot.
        """
        logger.info(
            "PIPELINE_START | dry_run=%s | batch_size=%s | query=%s",
            self._dry_run,
            self._batch_size,
            self._inbox_query,
        )
        next_token: Optional[str] = None

        try:
            while True:
                # —— Fetch ——
                summaries, next_token = self._repository.list_batch(
                    max_results=self._batch_size,
                    page_token=next_token,
                    query=self._inbox_query,
                )
                if not summaries:
                    logger.info("PIPELINE_END | inbox_empty | processed_total=%s", self._checkpoint.processed_count)
                    break

                self._checkpoint.stats["fetched"] += len(summaries)
                logger.info("FETCH | batch_size=%s | next_token=%s", len(summaries), bool(next_token))

                for summary in summaries:
                    self._process_one(summary)
                    self._checkpoint.processed_count += 1

                self._save_checkpoint()
                if not next_token:
                    logger.info("PIPELINE_END | no_more_pages | processed_total=%s", self._checkpoint.processed_count)
                    break
        except KeyboardInterrupt:
            self._save_checkpoint()
            raise

        return self._checkpoint

    def _process_one(self, summary: EmailSummary) -> None:
        """Traite un email : HeuristicFilter → (AI si besoin) → DeletionGuardian → LabelManager / Trash."""
        email_id = summary.id

        # —— HeuristicFilter ——
        filter_input = self._summary_to_filter_input(summary)
        heuristic_result = self._heuristic_filter.evaluate(filter_input)
        logger.debug(
            "HEURISTIC | email_id=%s | status=%s | matched_rules=%s",
            email_id,
            heuristic_result.status.value,
            heuristic_result.matched_rules,
        )

        if heuristic_result.status == FilterStatus.PROTECTED:
            self._checkpoint.stats["protected"] += 1

        action_str = "keep"
        confidence = 0.5
        category_str: Optional[str] = None

        match heuristic_result.status:
            case FilterStatus.PROTECTED | FilterStatus.NEEDS_AI:
                self._checkpoint.stats["needs_ai"] += 1
                full_email = self._repository.get_email(summary)
                cr = self._classifier.classify(full_email)
                action_str = "delete" if cr.action == Action.TRASH else "keep"
                category_str = cr.category.full_name() if cr.category else None
                confidence = cr.confidence
                logger.info(
                    "AI_CLASSIFICATION | email_id=%s | action=%s | category=%s | confidence=%s",
                    email_id,
                    action_str,
                    category_str,
                    confidence,
                )
            case FilterStatus.CANDIDATE_FOR_DELETION:
                action_str = "delete"
                confidence = 0.95
                logger.info(
                    "CANDIDATE_FOR_DELETION | email_id=%s | matched_rules=%s",
                    email_id,
                    heuristic_result.matched_rules,
                )
            case _:
                raise ValueError(f"Unhandled FilterStatus: {heuristic_result.status}")

        # —— DeletionGuardian ——
        guardian_input = DeletionGuardianInput(
            email_id=email_id,
            action=action_str,
            confidence=confidence,
            status=heuristic_result.status,
            has_attachments=summary.has_attachments,
            thread_message_count=1,
            category=category_str,
        )
        guardian_result = self._deletion_guardian.evaluate(guardian_input)

        # Guardian TRASH and unallowed labels are independent trash gates.
        label_name = guardian_result.suggested_label or category_str or ""
        match guardian_result.final_action:
            case FinalAction.TRASH:
                reason = (
                    ",".join(heuristic_result.matched_rules)
                    if heuristic_result.status == FilterStatus.CANDIDATE_FOR_DELETION
                    else "guardian"
                )
                self._trash(email_id, reason)
            case FinalAction.ARCHIVE:
                if not _is_allowed_label(label_name):
                    self._trash(email_id, "unallowed_label")
                else:
                    self._apply_label(email_id, label_name)
                    self._checkpoint.stats["labeled"] += 1
                    logger.info(
                        "LABEL | email_id=%s | label=%s | archive_inbox=true",
                        email_id,
                        label_name,
                    )
            case _:
                raise ValueError(f"Unhandled FinalAction: {guardian_result.final_action}")

    def _summary_to_filter_input(self, summary: EmailSummary) -> EmailFilterInput:
        sender_domain: Optional[str] = None
        if summary.sender and "@" in summary.sender:
            sender_domain = summary.sender.split("@")[-1].strip().lower()
        return EmailFilterInput(
            email_id=summary.id,
            has_attachments=summary.has_attachments,
            thread_message_count=1,
            subject=summary.subject or "",
            body_snippet=summary.snippet or "",
            sender_domain=sender_domain,
            sender_email=summary.sender,
            has_list_unsubscribe=summary.has_list_unsubscribe,
            has_list_id=summary.has_list_id,
            precedence=summary.precedence,
        )

    def _trash(self, email_id: str, reason: str) -> None:
        """Move to Gmail Trash (or log TRASH_DRY_RUN). Never permanently delete."""
        if not self._dry_run:
            self._repository.move_to_trash(email_id)
            logger.info("TRASH | email_id=%s | reason=%s", email_id, reason)
        else:
            logger.info("TRASH_DRY_RUN | email_id=%s | reason=%s", email_id, reason)
        self._checkpoint.stats["trashed"] += 1

    def _apply_label(self, email_id: str, label_name: str) -> None:
        """Apply the category label, then remove INBOX (archive). Never archive first."""
        if self._dry_run:
            logger.info("LABEL_DRY_RUN | email_id=%s | label=%s | archive_inbox=true", email_id, label_name)
            return
        label_id = self._label_manager.ensure_label(label_name)
        self._label_manager.apply_labels_to_message(email_id, [label_id])
        self._label_manager.archive_message(email_id)

    def _save_checkpoint(self) -> None:
        """Sauvegarde l'état courant dans le fichier checkpoint (sauf si skip_checkpoint)."""
        if self._skip_checkpoint or self._checkpoint_path is None:
            return
        try:
            with open(self._checkpoint_path, "w", encoding="utf-8") as f:
                json.dump(self._checkpoint.to_dict(), f, indent=2, ensure_ascii=False)
            logger.debug("CHECKPOINT_SAVED | path=%s | processed=%s", self._checkpoint_path, self._checkpoint.processed_count)
        except OSError as e:
            logger.warning("CHECKPOINT_SAVE_FAILED | path=%s | error=%s", self._checkpoint_path, e)

    def load_checkpoint(self) -> Optional[PipelineCheckpoint]:
        """Charge l'état depuis le fichier checkpoint (pour reprise manuelle si besoin)."""
        if self._checkpoint_path is None or not self._checkpoint_path.exists():
            return None
        try:
            with open(self._checkpoint_path, encoding="utf-8") as f:
                data = json.load(f)
            self._checkpoint = PipelineCheckpoint.from_dict(data)
            return self._checkpoint
        except (OSError, json.JSONDecodeError) as e:
            logger.warning("CHECKPOINT_LOAD_FAILED | path=%s | error=%s", self._checkpoint_path, e)
            return None


