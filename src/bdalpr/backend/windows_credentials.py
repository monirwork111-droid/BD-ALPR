"""Windows Credential Manager access for the local API token."""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from typing import Protocol


_CREDENTIAL_TYPE_GENERIC = 1
_CREDENTIAL_PERSIST_LOCAL_MACHINE = 2
_ERROR_NOT_FOUND = 1168
_API_TOKEN_TARGET = "BD-ALPR/LocalApiToken"
_API_TOKEN_USERNAME = "BD-ALPR"


class CredentialApi(Protocol):
    def read(self, target: str) -> str | None: ...

    def write(self, target: str, secret: str) -> None: ...

    def delete(self, target: str) -> bool: ...


class _FileTime(ctypes.Structure):
    _fields_ = [
        ("dwLowDateTime", wintypes.DWORD),
        ("dwHighDateTime", wintypes.DWORD),
    ]


class _CredentialAttributeW(ctypes.Structure):
    _fields_ = [
        ("Keyword", wintypes.LPWSTR),
        ("Flags", wintypes.DWORD),
        ("ValueSize", wintypes.DWORD),
        ("Value", ctypes.POINTER(wintypes.BYTE)),
    ]


class _CredentialW(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", _FileTime),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(wintypes.BYTE)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.POINTER(_CredentialAttributeW)),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


class _WindowsCredentialApi:
    """Thin ctypes wrapper over CredReadW/CredWriteW/CredDeleteW."""

    def __init__(self) -> None:
        if os.name != "nt":
            raise OSError("Windows Credential Manager is available only on Windows.")
        advapi32 = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        self._cred_read = advapi32.CredReadW
        self._cred_read.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.POINTER(_CredentialW)),
        ]
        self._cred_read.restype = wintypes.BOOL
        self._cred_write = advapi32.CredWriteW
        self._cred_write.argtypes = [ctypes.POINTER(_CredentialW), wintypes.DWORD]
        self._cred_write.restype = wintypes.BOOL
        self._cred_delete = advapi32.CredDeleteW
        self._cred_delete.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._cred_delete.restype = wintypes.BOOL
        self._cred_free = advapi32.CredFree
        self._cred_free.argtypes = [wintypes.LPVOID]
        self._cred_free.restype = None

    @staticmethod
    def _raise_last_error(action: str) -> None:
        error_code = ctypes.get_last_error()
        raise OSError(error_code, f"Windows Credential Manager {action} failed.")

    def read(self, target: str) -> str | None:
        credential = ctypes.POINTER(_CredentialW)()
        if not self._cred_read(
            target,
            _CREDENTIAL_TYPE_GENERIC,
            0,
            ctypes.byref(credential),
        ):
            if ctypes.get_last_error() == _ERROR_NOT_FOUND:
                return None
            self._raise_last_error("read")
        try:
            blob_size = credential.contents.CredentialBlobSize
            blob_pointer = credential.contents.CredentialBlob
            if blob_size == 0 or not blob_pointer:
                return None
            return ctypes.string_at(blob_pointer, blob_size).decode("utf-8")
        finally:
            self._cred_free(ctypes.cast(credential, wintypes.LPVOID))

    def write(self, target: str, secret: str) -> None:
        secret_bytes = secret.encode("utf-8")
        blob = ctypes.create_string_buffer(secret_bytes)
        credential = _CredentialW()
        credential.Type = _CREDENTIAL_TYPE_GENERIC
        credential.TargetName = target
        credential.Comment = "BD-ALPR local API bearer token"
        credential.CredentialBlobSize = len(secret_bytes)
        credential.CredentialBlob = ctypes.cast(
            blob,
            ctypes.POINTER(wintypes.BYTE),
        )
        credential.Persist = _CREDENTIAL_PERSIST_LOCAL_MACHINE
        credential.UserName = _API_TOKEN_USERNAME
        if not self._cred_write(ctypes.byref(credential), 0):
            self._raise_last_error("write")

    def delete(self, target: str) -> bool:
        if self._cred_delete(target, _CREDENTIAL_TYPE_GENERIC, 0):
            return True
        if ctypes.get_last_error() == _ERROR_NOT_FOUND:
            return False
        self._raise_last_error("delete")


class WindowsCredentialStore:
    """Store the local API token in the current Windows user's credential vault."""

    def __init__(
        self,
        api: CredentialApi | None = None,
        *,
        target_name: str = _API_TOKEN_TARGET,
    ) -> None:
        if api is None and os.name != "nt":
            raise OSError("Windows Credential Manager is available only on Windows.")
        if not target_name or len(target_name) > 32767:
            raise ValueError("Credential target name is invalid.")
        self._api = api or _WindowsCredentialApi()
        self._target_name = target_name

    def get_api_token(self) -> str | None:
        return self._api.read(self._target_name)

    def set_api_token(self, token: str) -> None:
        if not isinstance(token, str) or len(token) < 32:
            raise ValueError("API token must contain at least 32 characters.")
        self._api.write(self._target_name, token)

    def delete_api_token(self) -> bool:
        return self._api.delete(self._target_name)
