import logging
from pathlib import Path

from bdalpr.desktop import logging_config, paths


def test_app_paths_are_user_scoped_and_not_created_during_discovery(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "LocalAppData"))
    result = paths.get_app_paths()
    assert result.root == tmp_path / "LocalAppData" / "BD-ALPR"
    assert result.logs == result.root / "logs"
    assert not result.root.exists()


def test_app_paths_use_xdg_data_home_as_non_windows_fallback(monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    result = paths.get_app_paths()
    if paths.os.name == "nt":
        assert result.root == Path.home() / "AppData" / "Local" / "BD-ALPR"
    else:
        assert result.root == tmp_path / "xdg" / "BD-ALPR"


def test_ensure_app_directories_creates_only_expected_tree(tmp_path) -> None:
    root = tmp_path / "BD-ALPR"
    selected = paths.AppPaths(
        root=root,
        config=root / "config",
        data=root / "data",
        logs=root / "logs",
        cache=root / "cache",
        models=root / "models",
        datasets=root / "datasets",
        backups=root / "backups",
    )
    result = paths.ensure_app_directories(selected)
    assert result == selected
    assert all(
        directory.is_dir()
        for directory in (
            result.root,
            result.config,
            result.data,
            result.logs,
            result.cache,
            result.models,
            result.datasets,
            result.backups,
        )
    )
    assert paths.ensure_app_directories(selected) == selected


def test_configure_logging_is_idempotent_and_writes_utf8_log(tmp_path) -> None:
    root = tmp_path / "BD-ALPR"
    selected = paths.AppPaths(
        root=root,
        config=root / "config",
        data=root / "data",
        logs=root / "logs",
        cache=root / "cache",
        models=root / "models",
        datasets=root / "datasets",
        backups=root / "backups",
    )
    logger = logging_config.configure_logging(selected)
    handler_count = len(logger.handlers)
    logger.info("BD-ALPR startup test — বাংলা")
    logger.handlers[0].flush()

    same_logger = logging_config.configure_logging(selected)
    assert same_logger is logger
    assert len(logger.handlers) == handler_count
    log_file = Path(selected.logs) / "bdalpr.log"
    assert "BD-ALPR startup test" in log_file.read_text(encoding="utf-8")

    for handler in list(logger.handlers):
        if getattr(handler, "_bdalpr_handler", False):
            logger.removeHandler(handler)
            handler.close()
