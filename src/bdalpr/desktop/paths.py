"""User-scoped application paths for Windows and development environments."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppPaths:
    """Application-owned locations under the current user's local data directory."""

    root: Path
    config: Path
    data: Path
    logs: Path
    cache: Path
    models: Path
    datasets: Path
    backups: Path


def get_app_paths() -> AppPaths:
    """Resolve paths without creating directories or changing the host."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        root = Path(local_app_data) / "BD-ALPR"
    elif os.name == "nt":
        root = Path.home() / "AppData" / "Local" / "BD-ALPR"
    else:
        data_home = os.environ.get("XDG_DATA_HOME")
        root = (Path(data_home) if data_home else Path.home() / ".local" / "share") / "BD-ALPR"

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


def ensure_app_directories(paths: AppPaths | None = None) -> AppPaths:
    """Create only BD-ALPR's own user-scoped directories; never delete or overwrite."""
    selected = paths or get_app_paths()
    for directory in (
        selected.root,
        selected.config,
        selected.data,
        selected.logs,
        selected.cache,
        selected.models,
        selected.datasets,
        selected.backups,
    ):
        directory.mkdir(parents=True, exist_ok=True)
    return selected
