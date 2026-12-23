"""Backward-compatible LEGACY AI interface backed by the intelligence core."""
from typing import Any, Optional

from app.intelligence.core import ask, get_catalog, get_health


def ask_legacy(message: str, memories: Optional[list[Any]] = None) -> str:
    """Return plain text for existing LEGACY callers; provider selection is automatic."""
    result = ask(message, memories=memories, task="general")
    return result["text"]


__all__ = ["ask_legacy", "ask", "get_catalog", "get_health"]
