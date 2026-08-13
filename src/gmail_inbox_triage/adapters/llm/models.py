"""Normalized classification output shared by local LLM providers."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class AgentAction(str, Enum):
    """Recommended action for the email."""

    KEEP = "keep"
    ARCHIVE = "archive"
    DELETE = "delete"


class AgentClassificationResult(BaseModel):
    """Strict model output: a single JSON structure."""

    category: str = Field(..., description="Fixed or dynamic category")
    subcategory: Optional[str] = Field(None, description="Optional subcategory")
    action: AgentAction = Field(..., description="keep | archive | delete")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Score 0.0-1.0")
    reason: str = Field(..., description="Short justification")

    def to_api_dict(self) -> dict:
        """API / serialization representation (action as string)."""
        return {
            "category": self.category,
            "subcategory": self.subcategory,
            "action": self.action.value,
            "confidence": self.confidence,
            "reason": self.reason,
        }
