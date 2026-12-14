from bdalpr.environment import platform_profile


def test_windows_profile_selects_windows_installer_formats(monkeypatch) -> None:
    monkeypatch.setattr(platform_profile.platform, "system", lambda: "Windows")
    monkeypatch.setattr(platform_profile.platform, "machine", lambda: "AMD64")
    result = platform_profile.get_platform_profile()
    assert result.os_family == "windows"
    assert result.architecture == "amd64"
    assert result.installer_formats == ("exe", "msi")


def test_linux_profile_detects_wsl(monkeypatch) -> None:
    monkeypatch.setattr(platform_profile.platform, "system", lambda: "Linux")
    monkeypatch.setattr(platform_profile.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(
        platform_profile,
        "_read_text",
        lambda path: "microsoft-standard-wsl2" if path == "/proc/version" else "",
    )
    result = platform_profile.get_platform_profile()
    assert result.os_family == "linux"
    assert result.environment == "wsl"
    assert "deb" in result.installer_formats


def test_linux_profile_detects_container(monkeypatch) -> None:
    monkeypatch.setattr(platform_profile.platform, "system", lambda: "Linux")
    monkeypatch.setattr(platform_profile.platform, "machine", lambda: "aarch64")
    monkeypatch.setattr(platform_profile, "_read_text", lambda _path: "")
    monkeypatch.setattr(
        platform_profile, "_path_exists", lambda path: path == "/.dockerenv"
    )
    result = platform_profile.get_platform_profile()
    assert result.environment == "container"
    assert result.architecture == "aarch64"


def test_macos_profile_selects_dmg_and_pkg(monkeypatch) -> None:
    monkeypatch.setattr(platform_profile.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(platform_profile.platform, "machine", lambda: "arm64")
    result = platform_profile.get_platform_profile()
    assert result.os_family == "macos"
    assert result.installer_formats == ("dmg", "pkg")


def test_unknown_platform_does_not_claim_installer_support(monkeypatch) -> None:
    monkeypatch.setattr(platform_profile.platform, "system", lambda: "FreeBSD")
    monkeypatch.setattr(platform_profile.platform, "machine", lambda: "x86_64")
    result = platform_profile.get_platform_profile()
    assert result.os_family == "unknown"
    assert result.installer_formats == ()
    assert result.support_status == "requires_native_platform_validation"


def test_profile_dict_is_json_compatible(monkeypatch) -> None:
    monkeypatch.setattr(platform_profile.platform, "system", lambda: "Windows")
    monkeypatch.setattr(platform_profile.platform, "machine", lambda: "AMD64")
    result = platform_profile.platform_profile_as_dict()
    assert result["installer_formats"] == ["exe", "msi"]
    assert result["support_status"] == "requires_native_platform_validation"
