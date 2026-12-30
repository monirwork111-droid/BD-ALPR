[CmdletBinding()]
param(
  [string]$ExpectedInstallRoot = "",
  [string]$ExpectedVersion = "",
  [switch]$SelfTest
)

$ErrorActionPreference = "Stop"

function Test-SupportedWindowsPlatform {
  param(
    [string]$OsCaption,
    [string]$Architecture,
    [int]$ProductType
  )
  $supportedOs = $OsCaption -match '^(?:Microsoft\s+)?Windows\s+(?:10|11)(?:\s|$)'
  $supportedArchitecture = $Architecture -eq "X64"
  # Win32_OperatingSystem.ProductType: 1 = workstation, 2 = domain controller, 3 = server.
  $workstation = $ProductType -eq 1
  return ($supportedOs -and $supportedArchitecture -and $workstation)
}

if ($SelfTest) {
  $cases = @(
    @{ caption = "Microsoft Windows 10 Pro"; architecture = "X64"; product_type = 1; expected = $true },
    @{ caption = "Microsoft Windows 11 Pro"; architecture = "X64"; product_type = 1; expected = $true },
    @{ caption = "Windows 10 Enterprise"; architecture = "X64"; product_type = 1; expected = $true },
    @{ caption = "Microsoft Windows Server 2022"; architecture = "X64"; product_type = 3; expected = $false },
    @{ caption = "Microsoft Windows Server 2025"; architecture = "X64"; product_type = 3; expected = $false },
    @{ caption = "Microsoft Windows 11 Pro"; architecture = "Arm64"; product_type = 1; expected = $false },
    @{ caption = "Microsoft Windows 10 Pro"; architecture = "X86"; product_type = 1; expected = $false },
    @{ caption = "Microsoft Windows 11 Pro"; architecture = "X64"; product_type = 2; expected = $false },
    @{ caption = "Unknown Operating System"; architecture = "X64"; product_type = 1; expected = $false }
  )
  $results = @(
    foreach ($case in $cases) {
      $actual = Test-SupportedWindowsPlatform -OsCaption $case.caption -Architecture $case.architecture -ProductType $case.product_type
      [pscustomobject]@{
        os_caption = $case.caption
        architecture = $case.architecture
        product_type = $case.product_type
        expected = $case.expected
        actual = $actual
        passed = ($actual -eq $case.expected)
      }
    }
  )
  if (@($results | Where-Object { -not $_.passed }).Count -gt 0) {
    $results | ConvertTo-Json -Depth 4
    throw "Windows acceptance policy self-test failed."
  }
  [pscustomobject]@{ passed = $true; cases = $results } | ConvertTo-Json -Depth 4
  return
}

function Get-RegistryDisplayVersion {
  param([string]$Root)
  if (-not (Test-Path $Root)) { return $null }
  $item = Get-ItemProperty -Path $Root -ErrorAction SilentlyContinue
  if ($null -eq $item) { return $null }
  [pscustomobject]@{
    DisplayName = $item.DisplayName
    DisplayVersion = $item.DisplayVersion
    InstallLocation = $item.InstallLocation
    UninstallString = $item.UninstallString
  }
}

$os = Get-CimInstance Win32_OperatingSystem
$cs = Get-CimInstance Win32_ComputerSystem
$disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$($env:SystemDrive)'"
$arch = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()

$result = [ordered]@{
  collected_at_utc = [DateTime]::UtcNow.ToString("o")
  computer_name = $env:COMPUTERNAME
  os_caption = $os.Caption
  os_version = $os.Version
  os_build = $os.BuildNumber
  os_product_type = $os.ProductType
  architecture = $arch
  total_memory_gib = [math]::Round($cs.TotalPhysicalMemory / 1GB, 2)
  system_drive_free_gib = [math]::Round($disk.FreeSpace / 1GB, 2)
  powershell_version = $PSVersionTable.PSVersion.ToString()
  bd_alpr_uninstall_entries = @()
  checks = @()
}

$uninstallRoots = @(
  "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*",
  "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*",
  "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*"
)
$entries = foreach ($root in $uninstallRoots) {
  Get-ChildItem $root -ErrorAction SilentlyContinue | ForEach-Object {
    $entry = Get-RegistryDisplayVersion -Root $_.PSPath
    if ($entry -and $entry.DisplayName -like "BD-ALPR*") { $entry }
  }
}
$result.bd_alpr_uninstall_entries = @($entries)

$result.checks += [pscustomobject]@{
  name = "supported_windows_family"
  passed = (Test-SupportedWindowsPlatform -OsCaption $os.Caption -Architecture $arch -ProductType $os.ProductType)
  detail = "$($os.Caption); ProductType=$($os.ProductType)"
}
$result.checks += [pscustomobject]@{
  name = "x64_process_architecture"
  passed = ($arch -eq "X64")
  detail = $arch
}
$result.checks += [pscustomobject]@{
  name = "minimum_free_space_5_gib"
  passed = ($result.system_drive_free_gib -ge 5)
  detail = "$($result.system_drive_free_gib) GiB free on $env:SystemDrive"
}

if ($ExpectedInstallRoot) {
  $exe = Join-Path $ExpectedInstallRoot "BD-ALPR.exe"
  $result.checks += [pscustomobject]@{
    name = "expected_application_payload"
    passed = (Test-Path $exe)
    detail = $exe
  }
}

if ($ExpectedVersion) {
  $matches = @($result.bd_alpr_uninstall_entries | Where-Object { $_.DisplayVersion -eq $ExpectedVersion })
  $result.checks += [pscustomobject]@{
    name = "expected_registered_version"
    passed = ($matches.Count -gt 0)
    detail = $ExpectedVersion
  }
}

$result.checks += [pscustomobject]@{
  name = "read_only_probe"
  passed = $true
  detail = "CIM, registry and filesystem reads only; no installer, service, driver, firewall or security changes."
}

$result | ConvertTo-Json -Depth 6
