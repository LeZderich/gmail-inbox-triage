"""CLI entry point: parse args, load settings, build adapters, run the pipeline.

Usage:
  python -m email_classificator.main
  python -m email_classificator.main --dry-run
  python -m email_classificator.main --dry-run --no-checkpoint
"""

import argparse
import logging
import sys

from email_classificator.adapters import GmailEmailRepository, GmailLabelManager, build_email_classifier
from email_classificator.application.deletion_guardian_agent import DeletionGuardianAgent
from email_classificator.application.factory import build_heuristic_filter
from email_classificator.application.pipeline import EmailProcessingPipeline
from email_classificator.config import get_pipeline_settings, get_settings


def _setup_logging(log_level: str) -> None:
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "One-shot Gmail triage: heuristic filter → local LLM → deletion guardian "
            "→ label+archive or trash, until the inbox query is empty."
        )
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Log decisions only; do not trash or label.",
    )
    parser.add_argument(
        "--no-checkpoint",
        action="store_true",
        help="Do not write the checkpoint file after each batch.",
    )
    parser.add_argument(
        "--checkpoint-path",
        type=str,
        default=None,
        help="Checkpoint path (default: .checkpoint.json or PIPELINE_CHECKPOINT_PATH).",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default=None,
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Log level (default: PIPELINE_LOG_LEVEL or INFO).",
    )
    args = parser.parse_args()

    pipeline_settings = get_pipeline_settings()
    dry_run = args.dry_run or pipeline_settings.dry_run
    log_level = args.log_level or pipeline_settings.log_level
    _setup_logging(log_level)

    checkpoint_path = (
        args.checkpoint_path if args.checkpoint_path is not None else str(pipeline_settings.checkpoint_path)
    )
    skip_checkpoint = args.no_checkpoint

    repository = GmailEmailRepository()
    heuristic_filter = build_heuristic_filter()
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

    logger = logging.getLogger("email_classificator.pipeline")
    try:
        checkpoint = pipeline.run_until_inbox_empty()
        print(f"Done. Processed: {checkpoint.processed_count} | Stats: {checkpoint.stats}")
        return 0
    except KeyboardInterrupt:
        checkpoint = pipeline.checkpoint
        logger.info(
            "PIPELINE_INTERRUPTED | processed_total=%s | stats=%s",
            checkpoint.processed_count,
            checkpoint.stats,
        )
        print(
            f"Interrupted. Processed: {checkpoint.processed_count} | Stats: {checkpoint.stats}",
            file=sys.stderr,
        )
        return 130
    except Exception as e:
        logger.exception("PIPELINE_ERROR | %s", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
