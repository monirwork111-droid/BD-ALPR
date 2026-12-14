"""Read-only, dependency-light host environment inspection."""

from __future__ import annotations

import os
import platform
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class SystemInfo:
    """Basic host facts; unavailable measurements are represented as None."""

    operating_system: str
    os_release: str
    architecture: str
    processor: str
    logical_cpu_count: int | None
    total_memory_bytes: int | None


def _read_linux_memory_bytes() -> int | None:
    """Read MemTotal from procfs on Linux without requiring third-party packages."""
    meminfo = Path("/proc/meminfo")
    try:
        for line in meminfo.read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                fields = line.split()
                if len(fields) >= 2 and fields[1].isdigit():
                    return int(fields[1]) * 1024
    except (OSError, UnicodeError):
        return None
    return None


def _read_posix_memory_bytes() -> int | None:
    """Best-effort POSIX memory estimate; returns None when sysconf is unavailable."""
    if not hasattr(os, "sysconf"):
        return None
    try:
        page_size = os.sysconf("SC_PAGE_SIZE")
        page_count = os.sysconf("SC_PHYS_PAGES")
        if (
            isinstance(page_size, int)
            and isinstance(page_count, int)
            and page_size > 0
            and page_count > 0
        ):
            return page_size * page_count
    except (OSError, ValueError):
        return None
    return None


def get_system_info() -> SystemInfo:
    """Return safe, read-only system facts for diagnostics and installer decisions."""
    memory = _read_linux_memory_bytes() if platform.system() == "Linux" else None
    if memory is None:
        memory = _read_posix_memory_bytes()

    return SystemInfo(
        operating_system=platform.system() or "Unknown",
        os_release=platform.release() or "Unknown",
        architecture=platform.machine() or "Unknown",
        processor=platform.processor() or "Unknown",
        logical_cpu_count=os.cpu_count(),
        total_memory_bytes=memory,
    )


def system_info_as_dict() -> dict[str, str | int | None]:
    """Return system information in a JSON-serializable dictionary."""
    return asdict(get_system_info())
