"""Pattern-based redaction of recognized secrets.

The Redactor masks values matching a small set of well-known secret formats
before text is placed in handoff data, logs or other outputs.

Limitations (read before relying on this module):

* Detection is pattern-based. Secrets in unrecognized formats (custom
  tokens, bare passwords, encoded or split secrets) are NOT detected.
* ``redaction_count == 0`` only means that no known pattern matched. It is
  not evidence that the text is free of secrets.
* Heuristics can also produce false positives, e.g. prose that looks like a
  ``password: value`` assignment. Unquoted field values shorter than eight
  characters are deliberately not masked to limit such false positives.
* An unterminated private-key block is masked through the end of the input.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = ["PLACEHOLDER", "RedactionResult", "redact"]

PLACEHOLDER = "[REDACTED]"

_TOKEN_CHARS = r"A-Za-z0-9\-._~+/"
_PEM = (
    r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"
    r".*?(?:-----END (?:[A-Z0-9]+ )*PRIVATE KEY-----|\Z)"
)
_BEARER = (
    r"(?P<keep>\bbearer[ \t]+)"
    rf"(?=[{_TOKEN_CHARS}]*\d)[{_TOKEN_CHARS}]{{16,}}=*"
)
_FIELD = (
    r"(?P<keep>\b[\w-]*(?:api[_-]?key|token|password|passwd"
    r"|secret(?:[_-]?(?:access[_-]?)?key)?)"
    r"[\"']?[ \t]*[:=][ \t]*(?P<q>[\"'])?)"
    r"(?!\[REDACTED\]|bearer\s)"
    r"(?(q)(?:\\.|(?!(?P=q))[^\r\n])+|[^\s\"',;]{8,})"
)

# Order matters: specific formats run first so that the generic field
# pattern never re-masks (or double-counts) an already redacted value.
_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key", re.compile(_PEM, re.DOTALL)),
    (
        "github_token",
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})"),
    ),
    ("aws_access_key_id", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    (
        "prefixed_token",
        re.compile(
            r"\b(?:sk-[A-Za-z0-9_-]{20,}|(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}"
            r"|xox[abprs]-[A-Za-z0-9-]{10,}|AIza[A-Za-z0-9_-]{35})"
        ),
    ),
    ("bearer_token", re.compile(_BEARER, re.IGNORECASE)),
    ("secret_field", re.compile(_FIELD, re.IGNORECASE)),
)


@dataclass(frozen=True, slots=True)
class RedactionResult:
    """Outcome of a redaction pass.

    Attributes:
        text: The input with every recognized secret replaced by
            ``PLACEHOLDER``.
        redaction_count: Number of values detected and masked.
        categories: Sorted, de-duplicated names of the categories that
            matched. Original secret values are never stored in the result.

    A count of zero does not prove that the text contains no secrets.
    """

    text: str
    redaction_count: int
    categories: tuple[str, ...]


def _mask(match: re.Match[str]) -> str:
    """Replace a match, keeping any ``keep`` prefix (field name, ``Bearer``)."""
    return (match.groupdict().get("keep") or "") + PLACEHOLDER


def redact(text: str) -> RedactionResult:
    """Mask recognized secrets in ``text``.

    Args:
        text: Content to sanitize.

    Returns:
        A ``RedactionResult`` with the sanitized text, the number of masked
        values and the categories detected.

    Raises:
        TypeError: If ``text`` is not a ``str``. The message never includes
            the offending value.

    Example:
        >>> redact("password = 'sample-secret'").text
        "password = '[REDACTED]'"
    """
    if not isinstance(text, str):
        raise TypeError("text must be str")
    masked = text
    total = 0
    found: list[str] = []
    for category, pattern in _PATTERNS:
        masked, count = pattern.subn(_mask, masked)
        if count:
            total += count
            found.append(category)
    return RedactionResult(masked, total, tuple(sorted(found)))
