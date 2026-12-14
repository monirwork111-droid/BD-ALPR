"""Environment-provisioned bearer-token helpers for the loopback API."""

from __future__ import annotations

import secrets


MINIMUM_API_TOKEN_LENGTH = 32


def generate_api_token() -> str:
    """Generate a high-entropy token; callers must provision it securely."""
    return secrets.token_urlsafe(32)


def verify_bearer_token(authorization: str | None, expected_token: str | None) -> bool:
    """Validate an Authorization header with constant-time token comparison."""
    if not expected_token or len(expected_token) < MINIMUM_API_TOKEN_LENGTH:
        return False
    if not isinstance(authorization, str):
        return False

    scheme, separator, supplied_token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not supplied_token:
        return False
    return secrets.compare_digest(supplied_token, expected_token)
