import json

from bdalpr.environment import windows_inventory


def test_windows_inventory_parses_cim_payload(monkeypatch) -> None:
    payload = {
        "os": {
            "caption": "Microsoft Windows 11 Pro",
            "version": "10.0.22631",
            "build": "22631",
            "architecture": "64-bit",
            "total_memory_bytes": 17179869184,
        },
        "cpu": [{
            "name": "Test CPU",
            "physical_cores": 8,
            "logical_processors": 16,
        }],
        "gpu": [{
            "name": "Test Display Adapter",
            "driver_version": "31.0.1",
            "adapter_ram": 4293918720,
        }],
    }
    result = windows_inventory.parse_windows_inventory(json.dumps(payload))
    assert result is not None
    assert result.os_caption == "Microsoft Windows 11 Pro"
    assert result.os_build == "22631"
    assert result.total_memory_bytes == 17179869184
    assert result.physical_cores == 8
    assert result.logical_processors == 16
    assert result.gpus[0].driver_version == "31.0.1"
    assert "unverified" in result.gpus[0].memory_note


def test_windows_inventory_handles_single_gpu_object() -> None:
    payload = (
        '{"os":{"caption":"Windows","architecture":"64-bit"},'
        '"cpu":{"name":"CPU","physical_cores":4,"logical_processors":8},'
        '"gpu":{"name":"Adapter","driver_version":"1.0","adapter_ram":null}}'
    )
    result = windows_inventory.parse_windows_inventory(payload)
    assert result is not None
    assert len(result.gpus) == 1
    assert result.gpus[0].reported_adapter_memory_bytes is None


def test_windows_inventory_ignores_invalid_gpu_entries() -> None:
    payload = (
        '{"os":{},"cpu":[],"gpu":[null,{},'
        '{"name":"  ","driver_version":"x"},'
        '{"name":"Valid Adapter","adapter_ram":0}]}'
    )
    result = windows_inventory.parse_windows_inventory(payload)
    assert result is not None
    assert [gpu.name for gpu in result.gpus] == ["Valid Adapter"]
    assert result.gpus[0].reported_adapter_memory_bytes is None


def test_windows_inventory_rejects_invalid_json_and_shape() -> None:
    assert windows_inventory.parse_windows_inventory("not-json") is None
    assert windows_inventory.parse_windows_inventory("[]") is None
    assert windows_inventory.parse_windows_inventory('{"cpu":[]}') is None


def test_windows_inventory_probe_is_not_run_on_non_windows(monkeypatch) -> None:
    monkeypatch.setattr(windows_inventory.platform, "system", lambda: "Linux")
    monkeypatch.setattr(
        windows_inventory,
        "_run_powershell_query",
        lambda: (_ for _ in ()).throw(AssertionError("must not run")),
    )
    assert windows_inventory.get_windows_inventory() is None


def test_windows_inventory_probe_handles_missing_powershell(monkeypatch) -> None:
    monkeypatch.setattr(windows_inventory.platform, "system", lambda: "Windows")
    monkeypatch.setattr(windows_inventory.shutil, "which", lambda _name: None)
    assert windows_inventory.get_windows_inventory() is None


def test_windows_inventory_probe_handles_command_failure(monkeypatch) -> None:
    monkeypatch.setattr(windows_inventory.platform, "system", lambda: "Windows")
    monkeypatch.setattr(windows_inventory.shutil, "which", lambda _name: "powershell.exe")
    monkeypatch.setattr(windows_inventory, "_run_powershell_query", lambda: None)
    assert windows_inventory.get_windows_inventory() is None



def test_powershell_probe_uses_fixed_shell_free_command(monkeypatch) -> None:
    from types import SimpleNamespace

    captured = {}
    monkeypatch.setattr(
        windows_inventory.shutil, "which", lambda name: "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    )

    def fake_run(arguments, **kwargs):
        captured["arguments"] = arguments
        captured["kwargs"] = kwargs
        return SimpleNamespace(returncode=0, stdout='{"os":{}}')

    monkeypatch.setattr(windows_inventory.subprocess, "run", fake_run)
    assert windows_inventory._run_powershell_query() == '{"os":{}}'
    assert captured["kwargs"]["shell"] is False
    assert captured["kwargs"]["timeout"] == 8
    assert "-NoProfile" in captured["arguments"]
    assert "-NonInteractive" in captured["arguments"]
    assert "-ExecutionPolicy" not in captured["arguments"]


def test_powershell_probe_handles_timeout_and_nonzero_exit(monkeypatch) -> None:
    from types import SimpleNamespace
    import subprocess

    monkeypatch.setattr(windows_inventory.shutil, "which", lambda _name: "powershell.exe")
    monkeypatch.setattr(
        windows_inventory.subprocess,
        "run",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(subprocess.TimeoutExpired("powershell", 8)),
    )
    assert windows_inventory._run_powershell_query() is None

    monkeypatch.setattr(
        windows_inventory.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=1, stdout="", stderr="failed"),
    )
    assert windows_inventory._run_powershell_query() is None
