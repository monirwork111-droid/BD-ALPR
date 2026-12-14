import json
import subprocess
from types import SimpleNamespace

from bdalpr.environment import windows_prerequisites


def test_prerequisite_parser_reads_runtime_service_and_listener_data() -> None:
    payload = {
        "runtimes": [{"name": "python", "path": "C:/Python/python.exe"}],
        "services": [{
            "name": "postgresql-x64-16",
            "display_name": "PostgreSQL",
            "status": "Running",
            "start_type": "Auto",
        }],
        "listeners": [{
            "address": "127.0.0.1",
            "port": 5432,
            "process_id": 1234,
            "process_name": "postgres",
        }],
    }
    result = windows_prerequisites.parse_windows_prerequisites(json.dumps(payload))
    assert result is not None
    assert result.runtimes[0].name == "python"
    assert result.services[0].status == "Running"
    assert result.listeners[0].port == 5432
    assert result.listeners[0].process_name == "postgres"


def test_prerequisite_parser_handles_single_objects_and_missing_fields() -> None:
    payload = (
        '{"runtimes":{"name":"git","path":"C:/Git/git.exe"},'
        '"services":{"name":"Redis","status":"Stopped"},'
        '"listeners":{"address":"::","port":6379}}'
    )
    result = windows_prerequisites.parse_windows_prerequisites(payload)
    assert result is not None
    assert len(result.runtimes) == 1
    assert result.services[0].display_name is None
    assert result.listeners[0].process_id is None


def test_prerequisite_parser_skips_invalid_entries_and_ports() -> None:
    payload = (
        '{"runtimes":[null,{},{"name":"python","path":"  "}],'
        '"services":[null,{},{"name":"Redis"}],'
        '"listeners":[null,{},{"address":"127.0.0.1","port":0},'
        '{"address":"127.0.0.1","port":65536},'
        '{"address":"127.0.0.1","port":"8080","process_id":"42"}]}'
    )
    result = windows_prerequisites.parse_windows_prerequisites(payload)
    assert result is not None
    assert result.runtimes == ()
    assert len(result.services) == 1
    assert len(result.listeners) == 1
    assert result.listeners[0].port == 8080
    assert result.listeners[0].process_id == 42


def test_prerequisite_parser_rejects_invalid_top_level_data() -> None:
    assert windows_prerequisites.parse_windows_prerequisites("not-json") is None
    assert windows_prerequisites.parse_windows_prerequisites("[]") is None


def test_port_conflict_detection_only_uses_requested_valid_ports() -> None:
    inventory = windows_prerequisites.parse_windows_prerequisites(
        '{"listeners":['
        '{"address":"0.0.0.0","port":8000},'
        '{"address":"127.0.0.1","port":5432},'
        '{"address":"::","port":6379}]}'
    )
    assert inventory is not None
    conflicts = windows_prerequisites.find_port_conflicts(inventory, [8000, 7000, 0, 65536])
    assert [listener.port for listener in conflicts] == [8000]


def test_windows_prerequisites_not_run_on_non_windows(monkeypatch) -> None:
    monkeypatch.setattr(windows_prerequisites.platform, "system", lambda: "Linux")
    monkeypatch.setattr(
        windows_prerequisites,
        "_run_powershell_query",
        lambda: (_ for _ in ()).throw(AssertionError("must not run")),
    )
    assert windows_prerequisites.get_windows_prerequisites() is None


def test_windows_prerequisites_handles_missing_powershell(monkeypatch) -> None:
    monkeypatch.setattr(windows_prerequisites.platform, "system", lambda: "Windows")
    monkeypatch.setattr(windows_prerequisites.shutil, "which", lambda _name: None)
    assert windows_prerequisites.get_windows_prerequisites() is None


def test_windows_prerequisites_probe_uses_fixed_shell_free_command(monkeypatch) -> None:
    captured = {}
    monkeypatch.setattr(
        windows_prerequisites.shutil,
        "which",
        lambda _name: "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
    )

    def fake_run(arguments, **kwargs):
        captured["arguments"] = arguments
        captured["kwargs"] = kwargs
        return SimpleNamespace(returncode=0, stdout='{"runtimes":[]}')

    monkeypatch.setattr(windows_prerequisites.subprocess, "run", fake_run)
    assert windows_prerequisites._run_powershell_query() == '{"runtimes":[]}'
    assert captured["kwargs"]["shell"] is False
    assert captured["kwargs"]["timeout"] == 8
    assert "-NoProfile" in captured["arguments"]
    assert "-NonInteractive" in captured["arguments"]


def test_windows_prerequisites_probe_handles_timeout_and_command_failure(monkeypatch) -> None:
    monkeypatch.setattr(windows_prerequisites.shutil, "which", lambda _name: "powershell.exe")
    monkeypatch.setattr(
        windows_prerequisites.subprocess,
        "run",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            subprocess.TimeoutExpired("powershell", 8)
        ),
    )
    assert windows_prerequisites._run_powershell_query() is None

    monkeypatch.setattr(
        windows_prerequisites.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=1, stdout="", stderr="failed"),
    )
    assert windows_prerequisites._run_powershell_query() is None
