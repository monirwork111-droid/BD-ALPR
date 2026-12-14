"""Lightweight, read-only health snapshot for the Windows desktop shell."""

from __future__ import annotations

from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version

from bdalpr.environment.hardware import get_storage_info
from bdalpr.environment.platform_profile import get_platform_profile
from bdalpr.environment.system_info import get_system_info


@dataclass(frozen=True)
class DesktopHealthSnapshot:
    """Basic host facts; this is not an AI/runtime readiness certification."""

    application_version: str
    operating_system: str
    os_release: str
    architecture: str
    processor: str
    logical_cpu_count: int | None
    total_memory_bytes: int | None
    storage_free_bytes: int | None
    platform_environment: str
    shell_status: str = "available"
    ai_pipeline_status: str = "not_implemented"


def get_desktop_health_snapshot() -> DesktopHealthSnapshot:
    """Collect fast host facts without starting services or loading AI models."""
    try:
        app_version = version("bd-alpr")
    except PackageNotFoundError:
        app_version = "0.1.0+source"

    system = get_system_info()
    storage = get_storage_info()
    profile = get_platform_profile()
    return DesktopHealthSnapshot(
        application_version=app_version,
        operating_system=system.operating_system,
        os_release=system.os_release,
        architecture=system.architecture,
        processor=system.processor,
        logical_cpu_count=system.logical_cpu_count,
        total_memory_bytes=system.total_memory_bytes,
        storage_free_bytes=storage.free_bytes if storage is not None else None,
        platform_environment=profile.environment,
    )
