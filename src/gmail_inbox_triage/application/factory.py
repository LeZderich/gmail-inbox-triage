"""Composition helpers for application-layer agents."""

from gmail_inbox_triage.application.heuristic_filter_agent import HeuristicFilterAgent
from gmail_inbox_triage.domain.heuristic_rules import (
    default_candidate_deletion_rules,
    default_protection_rules,
)


def build_heuristic_filter() -> HeuristicFilterAgent:
    """Wire the default protection and bulk-mail deletion rule lists."""
    return HeuristicFilterAgent(
        rules=default_protection_rules(),
        candidate_for_deletion_rules=default_candidate_deletion_rules(),
    )
