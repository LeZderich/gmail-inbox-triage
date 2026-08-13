"""HeuristicFilterAgent : décide PROTECTED / CANDIDATE_FOR_DELETION / NEEDS_AI via une chaîne de règles."""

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
    Agent de filtrage heuristique (Chain of Responsibility).

    - Toute règle de protection qui matche → PROTECTED (matched_rules renseigné).
    - Aucune protection, mais une règle "candidate for deletion" matche → CANDIDATE_FOR_DELETION.
    - Sinon → NEEDS_AI (zéro faux négatif : en cas de doute, on ne supprime pas).
    """

    def __init__(
        self,
        rules: list[HeuristicRule] | None = None,
        candidate_for_deletion_rules: list[HeuristicRule] | None = None,
    ):
        """
        Args:
            rules: Règles de protection (ordre d'évaluation). Si None, utilise default_protection_rules().
            candidate_for_deletion_rules: Règles optionnelles qui marquent un email comme CANDIDATE_FOR_DELETION
                (évaluées seulement si aucune règle de protection ne matche).
        """
        self._rules: list[HeuristicRule] = rules if rules is not None else default_protection_rules()
        self._candidate_rules: list[HeuristicRule] = (
            candidate_for_deletion_rules
            if candidate_for_deletion_rules is not None
            else default_candidate_deletion_rules()
        )

    def evaluate(self, email: EmailFilterInput) -> HeuristicFilterResult:
        """
        Évalue un email et retourne le statut + les règles matchées.

        Contrainte : zéro faux négatif → en cas de doute, statut NEEDS_AI (pas de suppression).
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
        """Ajoute une règle de protection. Si index est donné, insère à cette position."""
        if index is not None:
            self._rules.insert(index, rule)
        else:
            self._rules.append(rule)

    def add_candidate_rule(self, rule: HeuristicRule) -> None:
        """Ajoute une règle pour CANDIDATE_FOR_DELETION (extensibilité)."""
        self._candidate_rules.append(rule)
