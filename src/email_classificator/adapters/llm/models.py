"""Normalized classification output shared by local LLM providers."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class AgentAction(str, Enum):
    """Action recommandée pour l'email."""

    KEEP = "keep"
    ARCHIVE = "archive"
    DELETE = "delete"


class AgentClassificationResult(BaseModel):
    """Sortie stricte du modèle : une seule structure JSON."""

    category: str = Field(..., description="Catégorie fixe ou dynamique")
    subcategory: Optional[str] = Field(None, description="Sous-catégorie optionnelle")
    action: AgentAction = Field(..., description="keep | archive | delete")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Score 0.0-1.0")
    reason: str = Field(..., description="Courte justification")

    def to_api_dict(self) -> dict:
        """Représentation pour API / sérialisation (action en string)."""
        return {
            "category": self.category,
            "subcategory": self.subcategory,
            "action": self.action.value,
            "confidence": self.confidence,
            "reason": self.reason,
        }
