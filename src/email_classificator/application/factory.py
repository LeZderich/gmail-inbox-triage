"""Composition helpers for application-layer agents."""

from email_classificator.application.heuristic_filter_agent import HeuristicFilterAgent
from email_classificator.domain.heuristic_rules import (
    default_candidate_deletion_rules,
    default_protection_rules,
)


def build_heuristic_filter() -> HeuristicFilterAgent:
    """Wire the default protection and bulk-mail deletion rule lists."""
    return HeuristicFilterAgent(
        rules=default_protection_rules(),
        candidate_for_deletion_rules=default_candidate_deletion_rules(),
    )
