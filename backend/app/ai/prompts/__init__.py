"""Versioned prompt foundation for MockMate Hire AI Intelligence modules."""
from app.ai.prompts.base import (
    DEFAULT_SAFETY_CONSTRAINTS,
    PromptTemplate,
    wrap_untrusted,
)

__all__ = ["DEFAULT_SAFETY_CONSTRAINTS", "PromptTemplate", "wrap_untrusted"]
