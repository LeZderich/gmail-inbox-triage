"""Application layer: use cases, pipeline orchestration, and batch processing."""

from email_classificator.application.batch_processor import DefaultBatchProcessor
from email_classificator.application.heuristic_filter_agent import HeuristicFilterAgent
from email_classificator.application.deletion_guardian_agent import DeletionGuardianAgent
from email_classificator.application.pipeline import EmailProcessingPipeline, PipelineCheckpoint
from email_classificator.application.use_cases import CleanInboxUseCase

__all__ = [
    "DefaultBatchProcessor",
    "CleanInboxUseCase",
    "HeuristicFilterAgent",
    "DeletionGuardianAgent",
    "EmailProcessingPipeline",
    "PipelineCheckpoint",
]
