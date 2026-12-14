"""Read-only storage and GPU inventory probes.

These probes report hardware candidates only. They do not install drivers,
change system configuration, or certify framework/runtime compatibility.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class StorageInfo:
    """Capacity for the filesystem containing the inspected path."""

    path: str
    total_bytes: int
    used_bytes: int
    free_bytes: int


@dataclass(frozen=True)
class GPUInfo:
    """A detected GPU or accelerator candidate; runtime support is not implied."""

    vendor: str
    name: str
    driver_version: str | None
    vram_bytes: int | None
    detection_method: str
    runtime_candidate: str
    notes: str


def get_storage_info(path: str | Path | None = None) -> StorageInfo | None:
    """Return filesystem capacity for path, or None if it cannot be inspected."""
    target = Path(path) if path is not None else Path.cwd()
    try:
        usage = shutil.disk_usage(target)
        resolved_path = str(target.resolve())
    except (OSError, RuntimeError):
        return None
    return StorageInfo(
        path=resolved_path,
        total_bytes=usage.total,
        used_bytes=usage.used,
        free_bytes=usage.free,
    )


def _run_read_only_command(arguments: list[str]) -> str | None:
    """Run a fixed, read-only inventory command without a shell."""
    try:
        result = subprocess.run(
            arguments,
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _windows_gpu_candidates() -> list[GPUInfo]:
    """Convert Windows CIM display adapters to candidates without trusting WMI VRAM."""
    from .windows_inventory import get_windows_inventory

    inventory = get_windows_inventory()
    if inventory is None:
        return []
    devices: list[GPUInfo] = []
    for adapter in inventory.gpus:
        lowered = adapter.name.lower()
        if "nvidia" in lowered:
            vendor, runtime = "NVIDIA", "CUDA (candidate; runtime unverified)"
        elif "amd" in lowered or "radeon" in lowered:
            vendor, runtime = "AMD", "ROCm (candidate; runtime unverified)"
        elif "intel" in lowered:
            vendor, runtime = "Intel", "Intel GPU backend (candidate; runtime unverified)"
        else:
            vendor, runtime = "Unknown", "Unknown (runtime unverified)"
        devices.append(
            GPUInfo(
                vendor=vendor,
                name=adapter.name,
                driver_version=adapter.driver_version,
                vram_bytes=None,
                detection_method="Windows Win32_VideoController CIM",
                runtime_candidate=runtime,
                notes=adapter.memory_note,
            )
        )
    return devices


def get_gpu_info() -> list[GPUInfo]:
    """Discover GPU candidates using read-only OS tools; never installs anything."""
    devices: list[GPUInfo] = []
    if platform.system() == "Windows":
        devices.extend(_windows_gpu_candidates())
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        output = _run_read_only_command(
            [
                nvidia_smi,
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader,nounits",
            ]
        )
        if output:
            for line in output.splitlines():
                fields = [part.strip() for part in line.split(",", maxsplit=2)]
                if len(fields) != 3 or not fields[0]:
                    continue
                try:
                    vram_bytes = int(fields[1]) * 1024 * 1024
                except ValueError:
                    vram_bytes = None
                devices.append(
                    GPUInfo(
                        vendor="NVIDIA",
                        name=fields[0],
                        driver_version=fields[2] or None,
                        vram_bytes=vram_bytes,
                        detection_method="nvidia-smi",
                        runtime_candidate="CUDA",
                        notes="GPU/driver detected; CUDA framework compatibility still requires a separate runtime test.",
                    )
                )

    rocm_smi = shutil.which("rocm-smi")
    if rocm_smi:
        output = _run_read_only_command([rocm_smi, "--showproductname"])
        if output:
            names = [
                line.strip()
                for line in output.splitlines()
                if line.strip() and ("card" in line.lower() or "gpu" in line.lower())
            ]
            if not names:
                names = ["AMD GPU reported by rocm-smi"]
            for name in names:
                devices.append(
                    GPUInfo(
                        vendor="AMD",
                        name=name,
                        driver_version=None,
                        vram_bytes=None,
                        detection_method="rocm-smi",
                        runtime_candidate="ROCm",
                        notes="ROCm utility responded; framework, GPU model, and OS compatibility must still be validated.",
                    )
                )

    system = platform.system()
    if system == "Linux":
        lspci = shutil.which("lspci")
        output = _run_read_only_command([lspci, "-nn"]) if lspci else None
        if output:
            for line in output.splitlines():
                lowered = line.lower()
                if any(token in lowered for token in ("vga compatible controller", "3d controller", "display controller")) and "intel" in lowered:
                    devices.append(
                        GPUInfo(
                            vendor="Intel",
                            name=line.split(": ", maxsplit=1)[-1],
                            driver_version=None,
                            vram_bytes=None,
                            detection_method="lspci",
                            runtime_candidate="Intel GPU backend (unverified)",
                            notes="PCI device identified; usable compute backend and driver are not verified.",
                        )
                    )
    elif system == "Darwin" and platform.machine().lower() in {"arm64", "aarch64"}:
        devices.append(
            GPUInfo(
                vendor="Apple",
                name="Apple Silicon integrated GPU",
                driver_version=None,
                vram_bytes=None,
                detection_method="platform.machine",
                runtime_candidate="Apple MPS (unverified)",
                notes="Apple Silicon architecture detected; PyTorch/MPS availability must be tested at runtime.",
            )
        )

    return devices


def hardware_info_as_dict(path: str | Path | None = None) -> dict[str, object]:
    """Return JSON-serializable storage and GPU inventory."""
    storage = get_storage_info(path)
    return {
        "storage": asdict(storage) if storage is not None else None,
        "gpus": [asdict(device) for device in get_gpu_info()],
        "runtime_compatibility_verified": False,
    }
