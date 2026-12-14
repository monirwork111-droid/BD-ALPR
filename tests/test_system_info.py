from types import SimpleNamespace

from bdalpr.environment import hardware
from bdalpr.environment.system_info import (
    SystemInfo,
    get_system_info,
    system_info_as_dict,
)


def test_system_info_has_required_fields() -> None:
    info = get_system_info()
    assert isinstance(info, SystemInfo)
    assert info.operating_system
    assert info.os_release
    assert info.architecture
    assert info.logical_cpu_count is None or info.logical_cpu_count > 0
    assert info.total_memory_bytes is None or info.total_memory_bytes > 0


def test_system_info_dictionary_is_serializable_shape() -> None:
    info = system_info_as_dict()
    assert set(info) == {
        "operating_system",
        "os_release",
        "architecture",
        "processor",
        "logical_cpu_count",
        "total_memory_bytes",
    }
    assert all(value is None or isinstance(value, (str, int)) for value in info.values())



def test_storage_info_reports_capacity(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        hardware.shutil,
        "disk_usage",
        lambda path: SimpleNamespace(total=1000, used=400, free=600),
    )
    result = hardware.get_storage_info(tmp_path)
    assert result is not None
    assert result.total_bytes == 1000
    assert result.used_bytes == 400
    assert result.free_bytes == 600


def test_storage_info_returns_none_when_unavailable(monkeypatch, tmp_path) -> None:
    def fail(_path):
        raise OSError("unavailable")

    monkeypatch.setattr(hardware.shutil, "disk_usage", fail)
    assert hardware.get_storage_info(tmp_path) is None


def test_nvidia_gpu_is_reported_as_candidate_not_verified(monkeypatch) -> None:
    monkeypatch.setattr(hardware.shutil, "which", lambda name: "/usr/bin/nvidia-smi" if name == "nvidia-smi" else None)
    monkeypatch.setattr(
        hardware,
        "_run_read_only_command",
        lambda _args: "NVIDIA RTX Test, 8192, 555.42" if "nvidia-smi" in _args[0] else None,
    )
    monkeypatch.setattr(hardware.platform, "system", lambda: "Windows")
    monkeypatch.setattr(hardware, "_windows_gpu_candidates", list)
    result = hardware.get_gpu_info()
    assert len(result) == 1
    assert result[0].vendor == "NVIDIA"
    assert result[0].vram_bytes == 8192 * 1024 * 1024
    assert result[0].runtime_candidate == "CUDA"
    assert "still requires" in result[0].notes


def test_no_gpu_tools_returns_empty_list(monkeypatch) -> None:
    monkeypatch.setattr(hardware.shutil, "which", lambda _name: None)
    monkeypatch.setattr(hardware.platform, "system", lambda: "Windows")
    monkeypatch.setattr(hardware, "_windows_gpu_candidates", list)
    assert hardware.get_gpu_info() == []


def test_apple_silicon_is_only_an_mps_candidate(monkeypatch) -> None:
    monkeypatch.setattr(hardware.shutil, "which", lambda _name: None)
    monkeypatch.setattr(hardware.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(hardware.platform, "machine", lambda: "arm64")
    result = hardware.get_gpu_info()
    assert len(result) == 1
    assert result[0].vendor == "Apple"
    assert "unverified" in result[0].runtime_candidate


def test_intel_linux_gpu_is_discovered_from_lspci(monkeypatch) -> None:
    monkeypatch.setattr(hardware.shutil, "which", lambda name: "/usr/bin/lspci" if name == "lspci" else None)
    monkeypatch.setattr(hardware.platform, "system", lambda: "Linux")
    monkeypatch.setattr(
        hardware,
        "_run_read_only_command",
        lambda _args: "00:02.0 VGA compatible controller: Intel Corporation UHD Graphics",
    )
    result = hardware.get_gpu_info()
    assert len(result) == 1
    assert result[0].vendor == "Intel"
    assert "unverified" in result[0].runtime_candidate


def test_hardware_dictionary_marks_runtime_unverified(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        hardware,
        "get_storage_info",
        lambda _path: hardware.StorageInfo(str(tmp_path), 10, 4, 6),
    )
    monkeypatch.setattr(hardware, "get_gpu_info", list)
    result = hardware.hardware_info_as_dict(tmp_path)
    assert result["runtime_compatibility_verified"] is False
    assert result["storage"]["free_bytes"] == 6
    assert result["gpus"] == []


def test_amd_gpu_is_reported_as_rocm_candidate(monkeypatch) -> None:
    monkeypatch.setattr(
        hardware.shutil,
        "which",
        lambda name: "/opt/rocm/bin/rocm-smi" if name == "rocm-smi" else None,
    )
    monkeypatch.setattr(hardware.platform, "system", lambda: "Windows")
    monkeypatch.setattr(hardware, "_windows_gpu_candidates", list)
    monkeypatch.setattr(
        hardware,
        "_run_read_only_command",
        lambda _args: "GPU[0] : AMD Radeon Test" if "rocm-smi" in _args[0] else None,
    )
    result = hardware.get_gpu_info()
    assert len(result) == 1
    assert result[0].vendor == "AMD"
    assert result[0].runtime_candidate == "ROCm"
    assert result[0].vram_bytes is None


def test_gpu_probe_failure_is_safe(monkeypatch) -> None:
    monkeypatch.setattr(
        hardware.shutil,
        "which",
        lambda name: "/usr/bin/nvidia-smi" if name == "nvidia-smi" else None,
    )
    monkeypatch.setattr(hardware.platform, "system", lambda: "Windows")
    monkeypatch.setattr(hardware, "_run_read_only_command", lambda _args: None)
    assert hardware.get_gpu_info() == []



def test_windows_cim_gpu_candidates_are_included(monkeypatch) -> None:
    candidate = hardware.GPUInfo(
        vendor="Intel",
        name="Intel UHD Graphics",
        driver_version="31.0",
        vram_bytes=None,
        detection_method="Windows Win32_VideoController CIM",
        runtime_candidate="Intel GPU backend (candidate; runtime unverified)",
        notes="WMI AdapterRAM may be capped or inaccurate; VRAM is unverified.",
    )
    monkeypatch.setattr(hardware.platform, "system", lambda: "Windows")
    monkeypatch.setattr(hardware, "_windows_gpu_candidates", lambda: [candidate])
    monkeypatch.setattr(hardware.shutil, "which", lambda _name: None)
    result = hardware.get_gpu_info()
    assert result == [candidate]
    assert result[0].vram_bytes is None
    assert "unverified" in result[0].runtime_candidate
