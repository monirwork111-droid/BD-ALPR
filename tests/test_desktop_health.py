from bdalpr.desktop import health
from bdalpr.environment.hardware import StorageInfo
from bdalpr.environment.platform_profile import PlatformProfile
from bdalpr.environment.system_info import SystemInfo


def test_desktop_health_snapshot_collects_host_facts(monkeypatch) -> None:
    monkeypatch.setattr(
        health,
        "get_system_info",
        lambda: SystemInfo(
            operating_system="Windows",
            os_release="11",
            architecture="AMD64",
            processor="Test CPU",
            logical_cpu_count=8,
            total_memory_bytes=16 * 1024**3,
        ),
    )
    monkeypatch.setattr(
        health,
        "get_storage_info",
        lambda: StorageInfo(path="C:/", total_bytes=100, used_bytes=40, free_bytes=60),
    )
    monkeypatch.setattr(
        health,
        "get_platform_profile",
        lambda: PlatformProfile(
            os_family="windows",
            architecture="amd64",
            environment="desktop_or_server",
            installer_formats=("exe", "msi"),
        ),
    )
    monkeypatch.setattr(health, "version", lambda _name: "0.1.0-test")

    result = health.get_desktop_health_snapshot()
    assert result.application_version == "0.1.0-test"
    assert result.operating_system == "Windows"
    assert result.logical_cpu_count == 8
    assert result.storage_free_bytes == 60
    assert result.platform_environment == "desktop_or_server"
    assert result.shell_status == "available"
    assert result.ai_pipeline_status == "not_implemented"


def test_desktop_health_snapshot_handles_unavailable_storage(monkeypatch) -> None:
    monkeypatch.setattr(
        health,
        "get_system_info",
        lambda: SystemInfo(
            operating_system="Windows",
            os_release="10",
            architecture="AMD64",
            processor="Unknown",
            logical_cpu_count=None,
            total_memory_bytes=None,
        ),
    )
    monkeypatch.setattr(health, "get_storage_info", lambda: None)
    monkeypatch.setattr(
        health,
        "get_platform_profile",
        lambda: PlatformProfile(
            os_family="windows",
            architecture="amd64",
            environment="desktop_or_server",
            installer_formats=("exe", "msi"),
        ),
    )
    monkeypatch.setattr(
        health,
        "version",
        lambda _name: (_ for _ in ()).throw(health.PackageNotFoundError),
    )

    result = health.get_desktop_health_snapshot()
    assert result.application_version == "0.1.0+source"
    assert result.storage_free_bytes is None
    assert result.total_memory_bytes is None


def test_overview_format_never_claims_ai_readiness() -> None:
    from bdalpr.desktop.window import _format_health

    snapshot = health.DesktopHealthSnapshot(
        application_version="0.1.0",
        operating_system="Windows",
        os_release="11",
        architecture="AMD64",
        processor="CPU",
        logical_cpu_count=8,
        total_memory_bytes=8 * 1024**3,
        storage_free_bytes=10 * 1024**3,
        platform_environment="desktop_or_server",
    )
    text = _format_health(snapshot)
    assert "AI pipeline status: NOT IMPLEMENTED" in text
    assert "8.0 GiB" in text



def test_desktop_entrypoint_reports_missing_optional_gui_dependency(monkeypatch) -> None:
    import builtins

    import pytest

    from bdalpr.desktop.app import main

    original_import = builtins.__import__

    def import_without_pyside(name, *args, **kwargs):
        if name.startswith("PySide6"):
            raise ImportError("PySide6 intentionally unavailable in this test")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", import_without_pyside)
    with pytest.raises(RuntimeError, match="PySide6 is required"):
        main([])
