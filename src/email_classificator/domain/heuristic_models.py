"""Modèles pour le filtre heuristique (HeuristicFilterAgent)."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class FilterStatus(str, Enum):
    """Statut de décision du filtre heuristique."""

    PROTECTED = "protected"
    CANDIDATE_FOR_DELETION = "candidate_for_deletion"
    NEEDS_AI = "needs_ai"


class EmailFilterInput(BaseModel):
    """Entrée minimale pour évaluer un email dans le filtre heuristique."""

    email_id: str = Field(..., description="Identifiant unique de l'email")
    has_attachments: bool = Field(default=False, description="Présence de pièces jointes")
    thread_message_count: int = Field(
        default=1,
        ge=1,
        description="Nombre de messages dans le fil (thread)",
    )
    subject: str = Field(default="", description="Sujet de l'email")
    body_snippet: str = Field(
        default="",
        description="Extrait du corps (snippet) pour recherche de mots-clés",
    )
    sender_domain: Optional[str] = Field(
        default=None,
        description="Domaine de l'expéditeur (ex: gmail.com, gouv.fr)",
    )
    sender_email: Optional[str] = Field(
        default=None,
        description="Adresse email complète de l'expéditeur (fallback pour extraire le domaine)",
    )
    has_list_unsubscribe: bool = Field(
        default=False,
        description="Header List-Unsubscribe présent (mailing list / newsletter)",
    )
    has_list_id: bool = Field(
        default=False,
        description="Header List-Id présent",
    )
    precedence: str = Field(
        default="",
        description="Header Precedence (bulk, list, junk)",
    )

    def get_domain(self) -> Optional[str]:
        """Retourne le domaine expéditeur (sender_domain ou extrait de sender_email)."""
        if self.sender_domain:
            return self.sender_domain.lower().strip()
        if self.sender_email and "@" in self.sender_email:
            return self.sender_email.split("@")[-1].lower().strip()
        return None

    def get_local_part(self) -> Optional[str]:
        """Local-part of the sender address (before @), lowercased."""
        if self.sender_email and "@" in self.sender_email:
            return self.sender_email.split("@")[0].lower().strip()
        return None


class HeuristicFilterResult(BaseModel):
    """Sortie du HeuristicFilterAgent (JSON attendu)."""

    email_id: str = Field(..., description="Identifiant de l'email")
    status: FilterStatus = Field(
        ...,
        description="protected | candidate_for_deletion | needs_ai",
    )
    matched_rules: list[str] = Field(
        default_factory=list,
        description="Liste des règles qui ont déclenché PROTECTED",
    )

    def model_dump_json_serializable(self) -> dict:
        """Sortie dict pour JSON avec status en string."""
        return {
            "email_id": self.email_id,
            "status": self.status.value,
            "matched_rules": self.matched_rules,
        }
