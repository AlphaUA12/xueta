"""Pattern-based redaction of recognized secrets."""

from relay_core.redact.sanitizer import PLACEHOLDER, RedactionResult, redact

__all__ = ["PLACEHOLDER", "RedactionResult", "redact"]
