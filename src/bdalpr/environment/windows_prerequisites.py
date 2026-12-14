"""Read-only Windows runtime, service, and TCP-listener inventory.

This module reports observable prerequisites only. It does not install runtimes,
start/stop services, reserve ports, or change firewall/network configuration.
"""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class RuntimeCommand:
    """A runtime/tool executable found on PATH; availability is not compatibility."""

    name: str
    path: str


@dataclass(frozen=True)
class WindowsService:
    """Selected service metadata reported by Windows."""

    name: str
    display_name: str | None
    status: str | None
    start_type: str | None


@dataclass(frozen=True)
class PortListener:
    """A TCP listening endpoint and its owning process when resolvable."""

    address: str
    port: int
    process_id: int | None
    process_name: str | None


@dataclass(frozen=True)
class WindowsPrerequisiteInventory:
    """Read-only runtime, selected service, and TCP listener inventory."""

    runtimes: tuple[RuntimeCommand, ...]
    services: tuple[WindowsService, ...]
    listeners: tuple[PortListener, ...]


_POWERSHELL_QUERY = r"""
$runtimeNames = @('python', 'py', 'nvidia-smi', 'rocm-smi', 'dotnet', 'node', 'git')
$runtimes = @($runtimeNames | ForEach-Object {
  $command = Get-Command -Name $_ -ErrorAction SilentlyContinue
  if ($command) {
    [pscustomobject]@{ name = $_; path = $command.Source }
  }
})
$services = @(Get-CimInstance -ClassName Win32_Service -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -match 'postgres|redis|docker|wsl|bdalpr' } |
  ForEach-Object {
    [pscustomobject]@{
      name = $_.Name
      display_name = $_.DisplayName
      status = $_.State
      start_type = $_.StartMode
    }
  })
$listeners = @()
if (Get-Command -Name Get-NetTCPConnection -ErrorAction SilentlyContinue) {
  $listeners = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    ForEach-Object {
      $process = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
      [pscustomobject]@{
        address = $_.LocalAddress
        port = $_.LocalPort
        process_id = $_.OwningProcess
        process_name = if ($process) { $process.ProcessName } else { $null }
      }
    })
}
[pscustomobject]@{
  runtimes = $runtimes
  services = $services
  listeners = $listeners
} | ConvertTo-Json -Depth 5 -Compress
"""


def _run_powershell_query() -> str | None:
    """Run the fixed read-only inventory query with a strict timeout and no shell."""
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
                "-Command",
                _POWERSHELL_QUERY,
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
            shell=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _records(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _text(value: Any) -> str | None:
    if value is None:
        return None
    result = str(value).strip()
    return result or None


def _positive_int(value: Any) -> int | None:
    try:
        result = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if result > 0 else None


def parse_windows_prerequisites(payload: str) -> WindowsPrerequisiteInventory | None:
    """Parse inventory JSON defensively; malformed top-level data returns None."""
    try:
        root = json.loads(payload)
    except (TypeError, json.JSONDecodeError):
        return None
    if not isinstance(root, dict):
        return None

    runtimes = tuple(
        RuntimeCommand(name=name, path=path)
        for item in _records(root.get("runtimes"))
        if (name := _text(item.get("name"))) and (path := _text(item.get("path")))
    )
    services = tuple(
        WindowsService(
            name=name,
            display_name=_text(item.get("display_name")),
            status=_text(item.get("status")),
            start_type=_text(item.get("start_type")),
        )
        for item in _records(root.get("services"))
        if (name := _text(item.get("name")))
    )

    listeners: list[PortListener] = []
    for item in _records(root.get("listeners")):
        address = _text(item.get("address"))
        port = _positive_int(item.get("port"))
        if not address or port is None or port > 65535:
            continue
        listeners.append(
            PortListener(
                address=address,
                port=port,
                process_id=_positive_int(item.get("process_id")),
                process_name=_text(item.get("process_name")),
            )
        )

    return WindowsPrerequisiteInventory(
        runtimes=runtimes,
        services=services,
        listeners=tuple(listeners),
    )


def find_port_conflicts(
    inventory: WindowsPrerequisiteInventory, required_ports: tuple[int, ...] | list[int]
) -> tuple[PortListener, ...]:
    """Return listeners occupying explicitly supplied application-required TCP ports."""
    ports = {port for port in required_ports if isinstance(port, int) and 1 <= port <= 65535}
    return tuple(listener for listener in inventory.listeners if listener.port in ports)


def get_windows_prerequisites() -> WindowsPrerequisiteInventory | None:
    """Return Windows prerequisite inventory only on Windows; otherwise None."""
    if platform.system() != "Windows":
        return None
    payload = _run_powershell_query()
    return parse_windows_prerequisites(payload) if payload else None


def windows_prerequisites_as_dict() -> dict[str, object] | None:
    """Return a JSON-compatible prerequisite inventory."""
    inventory = get_windows_prerequisites()
    return asdict(inventory) if inventory is not None else None
