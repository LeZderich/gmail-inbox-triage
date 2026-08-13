"""HeuristicFilterAgent: decide PROTECTED / CANDIDATE_FOR_DELETION / NEEDS_AI via a rule chain."""

from email_classificator.domain.heuristic_models import (
    EmailFilterInput,
    FilterStatus,
    HeuristicFilterResult,
)
from email_classificator.domain.heuristic_rules import (
    HeuristicRule,
    default_candidate_deletion_rules,
    default_protection_rules,
)


class HeuristicFilterAgent:
    """
    Heuristic filter agent (Chain of Responsibility).

    - Any matching protection rule → PROTECTED (matched_rules populated).
    - No protection, but a candidate-for-deletion rule matches → CANDIDATE_FOR_DELETION.
    - Otherwise → NEEDS_AI (zero false negatives: when in doubt, do not trash).
    """

    def __init__(
        self,
        rules: list[HeuristicRule] | None = None,
        candidate_for_deletion_rules: list[HeuristicRule] | None = None,
    ):
        """
        Args:
            rules: Protection rules (evaluation order). If None, uses default_protection_rules().
            candidate_for_deletion_rules: Optional rules that mark mail as CANDIDATE_FOR_DELETION
                (evaluated only when no protection rule matches).
        """
        self._rules: list[HeuristicRule] = rules if rules is not None else default_protection_rules()
        self._candidate_rules: list[HeuristicRule] = (
            candidate_for_deletion_rules
            if candidate_for_deletion_rules is not None
            else default_candidate_deletion_rules()
        )

    def evaluate(self, email: EmailFilterInput) -> HeuristicFilterResult:
        """
        Evaluate an email and return status + matched rules.

        Constraint: zero false negatives → when in doubt, status NEEDS_AI (no trash).
        """
        matched_rules: list[str] = []

        for rule in self._rules:
            if rule.matches(email):
                matched_rules.append(rule.rule_name)

        if matched_rules:
            return HeuristicFilterResult(
                email_id=email.email_id,
                status=FilterStatus.PROTECTED,
                matched_rules=matched_rules,
            )

        for rule in self._candidate_rules:
            if rule.matches(email):
                return HeuristicFilterResult(
                    email_id=email.email_id,
                    status=FilterStatus.CANDIDATE_FOR_DELETION,
                    matched_rules=[rule.rule_name],
                )

        return HeuristicFilterResult(
            email_id=email.email_id,
            status=FilterStatus.NEEDS_AI,
            matched_rules=[],
        )

    def add_rule(self, rule: HeuristicRule, index: int | None = None) -> None:
        """Add a protection rule. If index is given, insert at that position."""
        if index is not None:
            self._rules.insert(index, rule)
        else:
            self._rules.append(rule)

    def add_candidate_rule(self, rule: HeuristicRule) -> None:
        """Add a CANDIDATE_FOR_DELETION rule (extensibility)."""
        self._candidate_rules.append(rule)
