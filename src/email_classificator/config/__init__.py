"""Configuration."""

from email_classificator.config.settings import (
    PipelineSettings,
    get_pipeline_settings,
    get_settings,
)

__all__ = ["get_settings", "get_pipeline_settings", "PipelineSettings"]
