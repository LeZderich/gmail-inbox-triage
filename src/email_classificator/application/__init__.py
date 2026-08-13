"""Application layer: pipeline orchestration and heuristic / guardian agents."""

from email_classificator.application.deletion_guardian_agent import DeletionGuardianAgent
from email_classificator.application.factory import build_heuristic_filter
from email_classificator.application.heuristic_filter_agent import HeuristicFilterAgent
from email_classificator.application.pipeline import EmailProcessingPipeline, PipelineCheckpoint

__all__ = [
    "HeuristicFilterAgent",
    "DeletionGuardianAgent",
    "EmailProcessingPipeline",
    "PipelineCheckpoint",
    "build_heuristic_filter",
]
