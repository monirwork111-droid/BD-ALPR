import json

import pytest

from bdalpr.desktop.paths import AppPaths
from bdalpr.desktop.settings import (
    DesktopSettings,
    SettingsError,
    load_settings,
    save_settings,
)


def make_paths(tmp_path) -> AppPaths:
    root = tmp_path / "BD-ALPR"
    return AppPaths(
        root=root,
        config=root / "config",
        data=root / "data",
        logs=root / "logs",
        cache=root / "cache",
        models=root / "models",
        datasets=root / "datasets",
        backups=root / "backups",
    )


def test_missing_settings_return_safe_defaults_without_creating_files(tmp_path) -> None:
    selected = make_paths(tmp_path)
    assert load_settings(selected) == DesktopSettings()
    assert not selected.root.exists()


def test_settings_round_trip_and_versioned_json(tmp_path) -> None:
    selected = make_paths(tmp_path)
    expected = DesktopSettings(theme="dark", log_level="WARNING")
    destination = save_settings(expected, selected)

    assert destination == selected.config / "settings.json"
    assert load_settings(selected) == expected
    document = json.loads(destination.read_text(encoding="utf-8"))
    assert document == {
        "schema_version": 1,
        "theme": "dark",
        "log_level": "WARNING",
    }


def test_settings_save_replaces_file_without_leaving_temporary_files(tmp_path) -> None:
    selected = make_paths(tmp_path)
    save_settings(DesktopSettings(theme="light"), selected)
    save_settings(DesktopSettings(theme="dark"), selected)

    assert load_settings(selected).theme == "dark"
    assert list(selected.config.glob(".settings-*.tmp")) == []


@pytest.mark.parametrize(
    "document",
    [
        [],
        {"schema_version": 99, "theme": "dark", "log_level": "INFO"},
        {"schema_version": 1, "theme": "neon", "log_level": "INFO"},
        {"schema_version": 1, "theme": "dark", "log_level": "TRACE"},
        {"schema_version": True, "theme": "dark", "log_level": "INFO"},
        {"schema_version": 1, "theme": "dark", "log_level": "INFO", "password": "secret"},
    ],
)
def test_invalid_settings_are_rejected_and_not_overwritten(tmp_path, document) -> None:
    selected = make_paths(tmp_path)
    selected.config.mkdir(parents=True)
    settings_file = selected.config / "settings.json"
    original = json.dumps(document)
    settings_file.write_text(original, encoding="utf-8")

    with pytest.raises(SettingsError):
        load_settings(selected)

    assert settings_file.read_text(encoding="utf-8") == original


def test_malformed_and_oversized_settings_are_rejected(tmp_path) -> None:
    selected = make_paths(tmp_path)
    selected.config.mkdir(parents=True)
    settings_file = selected.config / "settings.json"

    settings_file.write_text("{broken", encoding="utf-8")
    with pytest.raises(SettingsError, match="Cannot read settings safely"):
        load_settings(selected)

    settings_file.write_text(" " * (64 * 1024 + 1), encoding="utf-8")
    with pytest.raises(SettingsError, match="64 KiB"):
        load_settings(selected)


def test_settings_do_not_accept_unvalidated_object_types(tmp_path) -> None:
    selected = make_paths(tmp_path)
    with pytest.raises(SettingsError):
        save_settings(DesktopSettings(theme=None), selected)
