"""Tests for the pattern-based Redactor.

All credentials below are synthetic. They are assembled from fragments so
that secret scanners do not flag this file.
"""

from __future__ import annotations

import pytest

from relay_core.redact import PLACEHOLDER, RedactionResult, redact

GITHUB = "ghp_" + "a1B2" * 9
GITHUB_FINE = "github_pat_" + "A1" * 15
AWS = "AKIA" + "ABCDEFGH12345678"
SK = "sk-" + "test" * 8
SLACK = "xoxb-" + "1234567890-abcdef"
BEARER = "abc123DEF456ghi789"
PASSWORD = "sample22sample"
PEM_HEAD = "-----BEGIN " + "RSA PRIVATE KEY-----"
PEM_BODY = "FAKEFAKEFAKEFAKE" * 4
PEM = PEM_HEAD + "\n" + PEM_BODY + "\n-----END " + "RSA PRIVATE KEY-----"

# (category, secret, template); "<S>" marks where the secret sits.
CASES = [
    ("github_token", GITHUB, "use <S> here"),
    ("github_token", GITHUB_FINE, "use <S> here"),
    ("aws_access_key_id", AWS, "id=<S>"),
    ("prefixed_token", SK, "using <S> now"),
    ("prefixed_token", SLACK, "using <S> now"),
    ("bearer_token", BEARER, "Authorization: Bearer <S>"),
    ("bearer_token", BEARER, "authorization: BEARER <S>"),
    ("secret_field", PASSWORD, 'api_key = "<S>"'),
    ("secret_field", PASSWORD, "API_KEY=<S>"),
    ("secret_field", "sample22", "PASSWORD: <S>"),
    ("secret_field", "sampletoken123", '{"access_token": "<S>"}'),
    ("secret_field", "samplestring123", "client_secret=<S>"),
    ("secret_field", "sample phrase", "password: '<S>'"),
    ("private_key", PEM, "key:\n<S>\nend"),
    ("private_key", PEM_HEAD, "x <S>"),
    ("private_key", PEM_HEAD + "\n" + PEM_BODY, "<S>"),
]

UNCHANGED = [
    "",
    "Hello, world.",
    "The password must be rotated every 90 days.",
    "Reset your password: contact support",
    "max_tokens: 100",
    "token_count=123456789",
    "password:",
    "password=short",
    "api_key = ''",
    "bearer of bad news",
    "Bearer instruments are sold daily",
    "Bearer",
    "AKIA123",
    "AKIA" + "a" * 16,
    "ghp_short",
    "sk-",
    "see disk-usage-report-for-the-whole-month",
    "BEGIN PRIVATE KEY",
]


@pytest.mark.parametrize(
    ("category", "secret", "template"),
    CASES,
    ids=[f"{c}-{i}" for i, (c, _, _) in enumerate(CASES)],
)
def test_detects_category(category: str, secret: str, template: str) -> None:
    result = redact(template.replace("<S>", secret))
    assert result.text == template.replace("<S>", PLACEHOLDER)
    assert result.redaction_count == 1
    assert result.categories == (category,)
    assert secret not in result.text
    assert secret not in repr(result)


@pytest.mark.parametrize("text", UNCHANGED)
def test_ordinary_or_incomplete_text_is_unchanged(text: str) -> None:
    assert redact(text) == RedactionResult(text, 0, ())


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('password: "sample\'s-secret-value"', 'password: "[REDACTED]"'),
        ("password: 'sample\"s-secret-value'", "password: '[REDACTED]'"),
        ("password: \"unfinished sample's-secret-value", 'password: "[REDACTED]'),
        ('password: "escaped \\" quote and suffix"', 'password: "[REDACTED]"'),
    ],
)
def test_quoted_secret_does_not_leak_on_embedded_or_unclosed_quotes(
    text: str, expected: str
) -> None:
    result = redact(text)
    assert result.text == expected
    assert result.redaction_count == 1
    assert result.categories == ("secret_field",)


def test_truncated_pem_masks_short_body() -> None:
    body = "A1B2C3D4"
    result = redact(f"{PEM_HEAD}\n{body}")
    assert result.text == PLACEHOLDER
    assert body not in result.text
    assert result.redaction_count == 1
    assert result.categories == ("private_key",)


def test_unclosed_pem_masks_body_and_remaining_text() -> None:
    text = f"before\n{PEM_HEAD}\n{PEM_BODY}\nunfinished trailing text"
    result = redact(text)
    assert result.text == f"before\n{PLACEHOLDER}"
    assert PEM_BODY not in result.text
    assert "unfinished trailing text" not in result.text
    assert result.redaction_count == 1
    assert result.categories == ("private_key",)


def test_empty_input() -> None:
    assert redact("") == RedactionResult("", 0, ())


def test_multiple_secrets_and_sorted_categories() -> None:
    text = f"gh={GITHUB}\naws={AWS}\npassword: {PASSWORD}\n{PEM}"
    result = redact(text)
    assert result.redaction_count == 4
    assert result.categories == (
        "aws_access_key_id",
        "github_token",
        "private_key",
        "secret_field",
    )
    for secret in (GITHUB, AWS, PASSWORD, PEM_BODY):
        assert secret not in result.text


def test_same_category_counted_per_value() -> None:
    result = redact(f"{GITHUB} and {GITHUB_FINE}")
    assert result.text == f"{PLACEHOLDER} and {PLACEHOLDER}"
    assert result.redaction_count == 2
    assert result.categories == ("github_token",)


def test_specific_pattern_wins_over_field_pattern() -> None:
    result = redact(f"token={GITHUB}")
    assert result.text == f"token={PLACEHOLDER}"
    assert result.redaction_count == 1


def test_bearer_value_inside_field_is_counted_once() -> None:
    result = redact(f"token: Bearer {BEARER}")
    assert result.text == f"token: Bearer {PLACEHOLDER}"
    assert result.redaction_count == 1


def test_redaction_is_idempotent() -> None:
    first = redact(f"password: {PASSWORD} {GITHUB}")
    assert redact(first.text) == RedactionResult(first.text, 0, ())


def test_non_string_input_raises_without_leaking_value() -> None:
    with pytest.raises(TypeError, match="text must be str") as excinfo:
        redact(GITHUB.encode())  # type: ignore[arg-type]
    assert GITHUB not in str(excinfo.value)


def test_result_makes_no_safety_claim() -> None:
    result = redact("nothing to see")
    assert not hasattr(result, "safe_to_forward")
    assert result.redaction_count == 0


def test_mismatched_pem_end_marker_masks_to_end() -> None:
    text = f"{PEM_HEAD}\n{PEM_BODY}\n-----END PRIVATE KEY-----\ntrailing text"
    result = redact(text)

    assert result.text == PLACEHOLDER
    assert PEM_BODY not in result.text
    assert "trailing text" not in result.text
    assert result.redaction_count == 1
    assert result.categories == ("private_key",)
