"""Read-only identification of host platform and installation environment."""

from __future__ import annotations

import platform
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class PlatformProfile:
    """Host platform facts used to choose an installer family, not claim support."""

    os_family: str
    architecture: str
    environment: str
    installer_formats: tuple[str, ...]
    support_status: str = "requires_native_platform_validation"


def _read_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").lower()
    except OSError:
        return ""


def _path_exists(path: str) -> bool:
    """Check a host path; isolated to keep platform probes straightforward to test."""
    return Path(path).exists()


def _linux_environment() -> str:
    """Identify WSL/container markers conservatively; otherwise report native_or_unknown."""
    version_text = _read_text("/proc/version") + _read_text("/proc/sys/kernel/osrelease")
    if "microsoft" in version_text or "wsl" in version_text:
        return "wsl"
    if _path_exists("/.dockerenv") or _path_exists("/run/.containerenv"):
        return "container"
    cgroup = _read_text("/proc/1/cgroup")
    if any(marker in cgroup for marker in ("docker", "kubepods", "containerd", "lxc")):
        return "container"
    return "native_or_unknown"


def get_platform_profile() -> PlatformProfile:
    """Return a best-effort platform profile without installing or changing anything."""
    system = platform.system().lower()
    architecture = platform.machine().lower() or "unknown"

    if system == "windows":
        family, environment, formats = "windows", "desktop_or_server", ("exe", "msi")
    elif system == "linux":
        family, environment, formats = "linux", _linux_environment(), (
            "deb",
            "rpm",
            "appimage",
        )
    elif system == "darwin":
        family, environment, formats = "macos", "desktop", ("dmg", "pkg")
    else:
        family, environment, formats = "unknown", "unknown", ()

    return PlatformProfile(
        os_family=family,
        architecture=architecture,
        environment=environment,
        installer_formats=formats,
    )


def platform_profile_as_dict() -> dict[str, object]:
    """Return a JSON-compatible profile for diagnostics and installer planning."""
    result = asdict(get_platform_profile())
    result["installer_formats"] = list(result["installer_formats"])
    return result
