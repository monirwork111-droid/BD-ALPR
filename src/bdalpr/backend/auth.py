"""Environment-provisioned bearer-token helpers for the loopback API."""

import os
import secrets
from typing import Protocol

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



class ApiTokenStore(Protocol):
    """Minimal interface required for persistent API token storage."""

    def get_api_token(self) -> str | None: ...

    def set_api_token(self, token: str) -> None: ...


def get_or_create_api_token(store: ApiTokenStore) -> str:
    """Reuse a valid stored token or create one once; never silently rotate."""
    existing = store.get_api_token()
    if existing is not None:
        if len(existing) < MINIMUM_API_TOKEN_LENGTH:
            raise RuntimeError(
                "The stored local API token is invalid; remove it explicitly before regeneration."
            )
        return existing

    token = generate_api_token()
    store.set_api_token(token)
    return token


def resolve_api_token(
    *,
    environment_token: str | None = None,
    credential_store: ApiTokenStore | None = None,
    is_windows: bool | None = None,
) -> str:
    """Resolve an explicit environment token or persist one in Windows Credential Manager."""
    selected_environment_token = (
        environment_token
        if environment_token is not None
        else os.environ.get("BDALPR_API_TOKEN")
    )
    if selected_environment_token:
        if len(selected_environment_token) < MINIMUM_API_TOKEN_LENGTH:
            raise RuntimeError("BDALPR_API_TOKEN must contain at least 32 characters.")
        return selected_environment_token

    windows = os.name == "nt" if is_windows is None else is_windows
    if credential_store is None:
        if not windows:
            raise RuntimeError(
                "Set BDALPR_API_TOKEN outside Windows or configure Windows Credential Manager."
            )
        from bdalpr.backend.windows_credentials import WindowsCredentialStore

        credential_store = WindowsCredentialStore()
    return get_or_create_api_token(credential_store)
