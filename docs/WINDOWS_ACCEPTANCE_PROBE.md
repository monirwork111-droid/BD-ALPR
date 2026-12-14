# Windows acceptance probe

`scripts/windows_acceptance_probe.ps1` is a read-only PowerShell probe for Windows 10/11 x64 acceptance preparation. It records OS/build, process architecture, RAM, system-drive free space, PowerShell version, BD-ALPR uninstall registry entries and optional installed-payload/version checks.

## Usage

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\windows_acceptance_probe.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\windows_acceptance_probe.ps1 `
  -ExpectedInstallRoot "C:\\Program Files\\BD-ALPR" `
  -ExpectedVersion "0.1.0"
```

The probe only reads CIM, registry and filesystem metadata. It does not install software, start/stop services, change drivers, modify the firewall, or alter security settings. The `ExecutionPolicy Bypass` flag is only for running the supplied script in a controlled acceptance session; the script itself does not change system policy.
