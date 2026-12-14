"""Validated, versioned JSON settings for the BD-ALPR desktop application."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from bdalpr.desktop.paths import AppPaths, ensure_app_directories


_SETTINGS_FILENAME = "settings.json"
_MAX_SETTINGS_BYTES = 64 * 1024
_SCHEMA_VERSION = 1
_ALLOWED_THEMES = {"system", "light", "dark"}
_ALLOWED_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR"}


class SettingsError(ValueError):
    """Raised when persisted settings are invalid or cannot be safely interpreted."""


@dataclass(frozen=True)
class DesktopSettings:
    """User preferences; credentials and secrets must never be stored here."""

    theme: str = "system"
    log_level: str = "INFO"


def _validate_settings(value: Any) -> DesktopSettings:
    if not isinstance(value, dict):
        raise SettingsError("Settings document must be a JSON object.")

    allowed = {"schema_version", "theme", "log_level"}
    unknown = set(value) - allowed
    if unknown:
        raise SettingsError(f"Unknown settings field(s): {', '.join(sorted(unknown))}")

    schema_version = value.get("schema_version", _SCHEMA_VERSION)
    if type(schema_version) is not int or schema_version != _SCHEMA_VERSION:
        raise SettingsError(f"Unsupported settings schema version: {schema_version!r}")

    theme = value.get("theme", "system")
    log_level = value.get("log_level", "INFO")
    if not isinstance(theme, str) or theme not in _ALLOWED_THEMES:
        raise SettingsError("Invalid theme setting.")
    if not isinstance(log_level, str) or log_level not in _ALLOWED_LOG_LEVELS:
        raise SettingsError("Invalid log_level setting.")

    return DesktopSettings(theme=theme, log_level=log_level)


def load_settings(paths: AppPaths | None = None) -> DesktopSettings:
    """Load validated settings; missing files use defaults, invalid files are preserved."""
    selected = paths or get_paths()
    settings_file = selected.config / _SETTINGS_FILENAME
    if not settings_file.exists():
        return DesktopSettings()

    try:
        if settings_file.stat().st_size > _MAX_SETTINGS_BYTES:
            raise SettingsError("Settings file exceeds the 64 KiB safety limit.")
        raw = settings_file.read_text(encoding="utf-8")
        document = json.loads(raw)
    except SettingsError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SettingsError(f"Cannot read settings safely: {exc}") from exc

    return _validate_settings(document)


def save_settings(
    settings: DesktopSettings,
    paths: AppPaths | None = None,
) -> Path:
    """Atomically persist validated preferences without exposing partial JSON files."""
    selected = ensure_app_directories(paths)
    validated = _validate_settings(
        {"schema_version": _SCHEMA_VERSION, **asdict(settings)}
    )
    destination = selected.config / _SETTINGS_FILENAME
    payload = json.dumps(
        {"schema_version": _SCHEMA_VERSION, **asdict(validated)},
        ensure_ascii=False,
        indent=2,
    ) + "\n"

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=selected.config,
            prefix=".settings-",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary.write(payload)
            temporary.flush()
            os.fsync(temporary.fileno())
            temporary_path = Path(temporary.name)
        os.replace(temporary_path, destination)
        temporary_path = None
    except OSError as exc:
        raise SettingsError(f"Cannot save settings safely: {exc}") from exc
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass

    return destination


def get_paths() -> AppPaths:
    """Resolve the standard user-scoped application directories."""
    from bdalpr.desktop.paths import get_app_paths

    return get_app_paths()
