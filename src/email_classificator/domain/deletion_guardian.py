"""Modèles pour le DeletionGuardianAgent : entrée/sortie et catégories critiques."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from email_classificator.domain.heuristic_models import FilterStatus


# Catégories pour lesquelles on n'autorise jamais la corbeille (aligné FIXED_CATEGORIES)
CRITICAL_CATEGORIES: frozenset[str] = frozenset({
    "Government",
    "Applications",
    "Invoices",
    "Hosting",
    "Work",
    "Finance",
})


class FinalAction(str, Enum):
    """Action finale décidée par le guardian."""

    TRASH = "trash"    # Corbeille autorisée
    ARCHIVE = "archive" # Archivage + label approprié


class DeletionGuardianInput(BaseModel):
    """Entrée pour évaluer si un email peut aller en corbeille."""

    email_id: str = Field(..., description="Identifiant unique de l'email")
    action: str = Field(..., description="Action proposée (ex: delete, keep)")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Score de confiance de la décision")
    status: FilterStatus = Field(..., description="Statut du filtre heuristique")
    has_attachments: bool = Field(default=False, description="Présence de pièces jointes")
    thread_message_count: int = Field(default=1, ge=1, description="Nombre de messages dans le fil")
    category: Optional[str] = Field(default=None, description="Catégorie / label proposé (ex: Invoices/Amazon)")


class DeletionGuardianResult(BaseModel):
    """Sortie du DeletionGuardianAgent : action finale et motif."""

    email_id: str = Field(..., description="Identifiant de l'email")
    final_action: FinalAction = Field(..., description="trash ou archive")
    suggested_label: Optional[str] = Field(default=None, description="Label à appliquer si archive")
    block_reasons: list[str] = Field(
        default_factory=list,
        description="Raisons pour lesquelles la corbeille a été refusée (vide si trash autorisé)",
    )


def is_critical_category(
    category: Optional[str],
    critical_categories: Optional[frozenset[str]] = None,
) -> bool:
    """
    Retourne True si la catégorie est critique (aucune suppression autorisée).

    Une catégorie est critique si son nom ou le préfixe (ex: Invoices/Amazon)
    est dans critical_categories (ou CRITICAL_CATEGORIES par défaut).
    """
    critical = critical_categories if critical_categories is not None else CRITICAL_CATEGORIES
    if not category or not category.strip():
        return False
    name = category.strip()
    if name in critical:
        return True
    top_level = name.split("/")[0].strip()
    return top_level in critical
