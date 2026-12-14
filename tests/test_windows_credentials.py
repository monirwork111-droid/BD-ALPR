import os
from uuid import uuid4

import pytest

from bdalpr.backend.auth import (
    MINIMUM_API_TOKEN_LENGTH,
    generate_api_token,
    get_or_create_api_token,
    resolve_api_token,
)
from bdalpr.backend.windows_credentials import WindowsCredentialStore


class FakeCredentialApi:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def read(self, target: str) -> str | None:
        return self.values.get(target)

    def write(self, target: str, secret: str) -> None:
        self.values[target] = secret

    def delete(self, target: str) -> bool:
        return self.values.pop(target, None) is not None


def test_windows_credential_store_wraps_read_write_and_delete() -> None:
    api = FakeCredentialApi()
    store = WindowsCredentialStore(api=api)
    token = generate_api_token()

    assert store.get_api_token() is None
    store.set_api_token(token)
    assert store.get_api_token() == token
    assert store.delete_api_token() is True
    assert store.delete_api_token() is False


def test_windows_credential_store_rejects_short_tokens() -> None:
    store = WindowsCredentialStore(api=FakeCredentialApi())
    with pytest.raises(ValueError, match="32 characters"):
        store.set_api_token("too-short")


def test_windows_credential_store_requires_windows_without_injected_api() -> None:
    if os.name == "nt":
        pytest.skip("Native Windows Credential Manager is available on this runner.")
    with pytest.raises(OSError, match="only on Windows"):
        WindowsCredentialStore()


def test_get_or_create_api_token_persists_once_and_reuses_existing_value() -> None:
    store = WindowsCredentialStore(api=FakeCredentialApi())

    first = get_or_create_api_token(store)
    second = get_or_create_api_token(store)

    assert len(first) >= MINIMUM_API_TOKEN_LENGTH
    assert second == first


def test_get_or_create_rejects_invalid_existing_secret_without_rotating() -> None:
    api = FakeCredentialApi()
    store = WindowsCredentialStore(api=api)
    store.set_api_token("x" * MINIMUM_API_TOKEN_LENGTH)
    api.values[next(iter(api.values))] = "invalid"

    with pytest.raises(RuntimeError, match="stored local API token is invalid"):
        get_or_create_api_token(store)
    assert store.get_api_token() == "invalid"


def test_resolve_api_token_prefers_valid_environment_value() -> None:
    token = "environment-token-" + ("x" * 40)
    assert resolve_api_token(environment_token=token, is_windows=False) == token


def test_resolve_api_token_uses_injected_credential_store_on_windows() -> None:
    store = WindowsCredentialStore(api=FakeCredentialApi())
    first = resolve_api_token(
        environment_token="",
        credential_store=store,
        is_windows=True,
    )
    second = resolve_api_token(
        environment_token="",
        credential_store=store,
        is_windows=True,
    )
    assert first == second
    assert len(first) >= MINIMUM_API_TOKEN_LENGTH


def test_resolve_api_token_requires_environment_token_off_windows() -> None:
    with pytest.raises(RuntimeError, match="Set BDALPR_API_TOKEN"):
        resolve_api_token(environment_token="", is_windows=False)


def test_resolve_api_token_rejects_short_environment_token() -> None:
    with pytest.raises(RuntimeError, match="32 characters"):
        resolve_api_token(environment_token="short", is_windows=True)


@pytest.mark.skipif(os.name != "nt", reason="Requires the native Windows Credential Manager.")
def test_native_windows_credential_manager_round_trip() -> None:
    store = WindowsCredentialStore(target_name=f"BD-ALPR/Test/{uuid4()}")
    token = generate_api_token()
    try:
        store.set_api_token(token)
        assert store.get_api_token() == token
    finally:
        store.delete_api_token()
