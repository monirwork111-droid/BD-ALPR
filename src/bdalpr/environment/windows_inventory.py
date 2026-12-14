"""Read-only Windows hardware and operating-system inventory.

Uses a fixed PowerShell/CIM query. No shell interpolation, configuration changes,
driver installation, registry writes, or administrator elevation are performed.
"""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class WindowsGPU:
    """Display adapter facts reported by Windows CIM; memory may be vendor-limited."""

    name: str
    driver_version: str | None
    reported_adapter_memory_bytes: int | None
    memory_note: str


@dataclass(frozen=True)
class WindowsInventory:
    """Best-effort Windows host inventory; missing CIM values remain None."""

    os_caption: str | None
    os_version: str | None
    os_build: str | None
    architecture: str
    cpu_name: str | None
    physical_cores: int | None
    logical_processors: int | None
    total_memory_bytes: int | None
    gpus: tuple[WindowsGPU, ...]


_POWERSHELL_QUERY = r"""
$os = Get-CimInstance -ClassName Win32_OperatingSystem
$cpu = @(Get-CimInstance -ClassName Win32_Processor)
$gpu = @(Get-CimInstance -ClassName Win32_VideoController)
[pscustomobject]@{
  os = [pscustomobject]@{
    caption = $os.Caption
    version = $os.Version
    build = $os.BuildNumber
    architecture = $os.OSArchitecture
    total_memory_bytes = [uint64]$os.TotalVisibleMemorySize * 1024
  }
  cpu = @($cpu | ForEach-Object {
    [pscustomobject]@{
      name = $_.Name
      physical_cores = $_.NumberOfCores
      logical_processors = $_.NumberOfLogicalProcessors
    }
  })
  gpu = @($gpu | ForEach-Object {
    [pscustomobject]@{
      name = $_.Name
      driver_version = $_.DriverVersion
      adapter_ram = $_.AdapterRAM
    }
  })
} | ConvertTo-Json -Depth 5 -Compress
"""


def _run_powershell_query() -> str | None:
    """Run one fixed, read-only CIM query with a strict timeout."""
    executable = shutil.which("powershell.exe") or shutil.which("powershell")
    if not executable:
        return None
    try:
        result = subprocess.run(
            [
                executable,
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                _POWERSHELL_QUERY,
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _optional_positive_int(value: Any) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if number > 0 else None


def _as_records(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def parse_windows_inventory(payload: str) -> WindowsInventory | None:
    """Parse CIM JSON defensively; malformed or structurally invalid data returns None."""
    try:
        root = json.loads(payload)
    except (TypeError, json.JSONDecodeError):
        return None
    if not isinstance(root, dict):
        return None

    os_data = root.get("os")
    if not isinstance(os_data, dict):
        return None
    cpu_records = _as_records(root.get("cpu"))
    gpu_records = _as_records(root.get("gpu"))
    cpu = cpu_records[0] if cpu_records else {}

    gpus: list[WindowsGPU] = []
    for item in gpu_records:
        name = _optional_text(item.get("name"))
        if not name:
            continue
        # Win32_VideoController.AdapterRAM is a 32-bit WMI field and can be capped.
        # Keep it explicitly labelled as a reported value, not verified VRAM.
        gpus.append(
            WindowsGPU(
                name=name,
                driver_version=_optional_text(item.get("driver_version")),
                reported_adapter_memory_bytes=_optional_positive_int(
                    item.get("adapter_ram")
                ),
                memory_note="WMI AdapterRAM may be capped or inaccurate; VRAM is unverified.",
            )
        )

    return WindowsInventory(
        os_caption=_optional_text(os_data.get("caption")),
        os_version=_optional_text(os_data.get("version")),
        os_build=_optional_text(os_data.get("build")),
        architecture=(
            _optional_text(os_data.get("architecture"))
            or platform.machine()
            or "Unknown"
        ),
        cpu_name=_optional_text(cpu.get("name")),
        physical_cores=_optional_positive_int(cpu.get("physical_cores")),
        logical_processors=_optional_positive_int(cpu.get("logical_processors")),
        total_memory_bytes=_optional_positive_int(os_data.get("total_memory_bytes")),
        gpus=tuple(gpus),
    )


def get_windows_inventory() -> WindowsInventory | None:
    """Return Windows CIM inventory only on Windows; unavailable probes return None."""
    if platform.system() != "Windows":
        return None
    payload = _run_powershell_query()
    return parse_windows_inventory(payload) if payload else None


def windows_inventory_as_dict() -> dict[str, object] | None:
    """Return a JSON-compatible inventory with GPUs represented as dictionaries."""
    inventory = get_windows_inventory()
    return asdict(inventory) if inventory is not None else None
