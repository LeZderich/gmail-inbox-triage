"""
Point d'entrée CLI du pipeline de traitement des emails.

Usage :
  python -m email_classificator.main
  python -m email_classificator.main --dry-run
  python -m email_classificator.main --dry-run --no-checkpoint

Variables d'environnement (optionnel) :
  PIPELINE_DRY_RUN=true|false
  PIPELINE_CHECKPOINT_PATH=.checkpoint.json
  PIPELINE_BATCH_SIZE=50
  PIPELINE_LOG_LEVEL=INFO
  PIPELINE_INBOX_QUERY=in:inbox -in:trash
"""

import argparse
import logging
import sys

from email_classificator.application.pipeline import EmailProcessingPipeline
from email_classificator.application.heuristic_filter_agent import HeuristicFilterAgent
from email_classificator.application.deletion_guardian_agent import DeletionGuardianAgent
from email_classificator.config import get_pipeline_settings, get_settings
from email_classificator.adapters import GmailEmailRepository, GmailLabelManager, build_email_classifier
from email_classificator.domain.heuristic_rules import (
    default_candidate_deletion_rules,
    default_protection_rules,
)


def _setup_logging(log_level: str) -> None:
    """Configure les logs : niveau et format exploitables (timestamp, niveau, message)."""
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Pipeline de traitement des emails : Fetch → HeuristicFilter → AI → DeletionGuardian → LabelManager (jusqu'à Inbox = 0)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Aucune action réelle (pas de trash, pas de label) ; logs uniquement.",
    )
    parser.add_argument(
        "--no-checkpoint",
        action="store_true",
        help="Désactive la sauvegarde du checkpoint après chaque lot.",
    )
    parser.add_argument(
        "--checkpoint-path",
        type=str,
        default=None,
        help="Chemin du fichier checkpoint (défaut: .checkpoint.json ou PIPELINE_CHECKPOINT_PATH).",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default=None,
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Niveau de log (défaut: PIPELINE_LOG_LEVEL ou INFO).",
    )
    args = parser.parse_args()

    # Configuration centralisée (env + overrides CLI)
    pipeline_settings = get_pipeline_settings()
    dry_run = args.dry_run or pipeline_settings.dry_run
    log_level = args.log_level or pipeline_settings.log_level
    _setup_logging(log_level)

    checkpoint_path = args.checkpoint_path if args.checkpoint_path is not None else str(pipeline_settings.checkpoint_path)
    skip_checkpoint = args.no_checkpoint

    # Construire les adapters et agents
    repository = GmailEmailRepository()
    heuristic_filter = HeuristicFilterAgent(
        rules=default_protection_rules(),
        candidate_for_deletion_rules=default_candidate_deletion_rules(),
    )
    classifier = build_email_classifier()
    settings = get_settings()
    if settings.classifier_provider == "lmstudio":
        model_name = settings.lmstudio_model
    elif settings.classifier_provider == "ollama":
        model_name = settings.ollama_model
    else:
        model_name = "unknown"
    logging.getLogger("email_classificator.pipeline").info(
        "CLASSIFIER | provider=%s | model=%s",
        settings.classifier_provider,
        model_name,
    )
    deletion_guardian = DeletionGuardianAgent()
    label_manager = GmailLabelManager()

    pipeline = EmailProcessingPipeline(
        repository=repository,
        heuristic_filter=heuristic_filter,
        classifier=classifier,
        deletion_guardian=deletion_guardian,
        label_manager=label_manager,
        dry_run=dry_run,
        checkpoint_path=checkpoint_path,
        batch_size=pipeline_settings.batch_size,
        inbox_query=pipeline_settings.inbox_query,
        skip_checkpoint=skip_checkpoint,
    )

    # One-shot : traiter jusqu'à Inbox = 0
    try:
        checkpoint = pipeline.run_until_inbox_empty()
        print(
            f"Terminé. Traités: {checkpoint.processed_count} | "
            f"Stats: {checkpoint.stats}"
        )
        return 0
    except Exception as e:
        logging.getLogger("email_classificator.pipeline").exception("PIPELINE_ERROR | %s", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
