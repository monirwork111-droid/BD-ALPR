[CmdletBinding()]
param(
    [string]$Version = "0.1.0",
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
$env:APP_VERSION = $Version
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if ($env:PROCESSOR_ARCHITECTURE -ne "AMD64") {
    throw "The Windows release build must run on an AMD64 (x64) Windows host. ARM64 and 32-bit hosts are not supported for this release."
}
python -c "import os, bdalpr; assert bdalpr.__version__ == os.environ['APP_VERSION'], f'version mismatch: {bdalpr.__version__}'"
if ($LASTEXITCODE -ne 0) { throw "Application and package versions do not match." }

if (-not $SkipTests) {
    python -m pytest
    if ($LASTEXITCODE -ne 0) { throw "pytest failed with exit code $LASTEXITCODE" }
    python -m ruff check .
    if ($LASTEXITCODE -ne 0) { throw "Ruff failed with exit code $LASTEXITCODE" }
}

python -m PyInstaller --noconfirm --clean --onedir --windowed --name BD-ALPR --paths src --collect-all PySide6 --distpath dist/app --workpath build/pyinstaller src/bdalpr/desktop/__main__.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }

$exe = Join-Path $root "dist/app/BD-ALPR/BD-ALPR.exe"
if (-not (Test-Path $exe)) { throw "Expected application executable was not produced: $exe" }

$process = Start-Process -FilePath $exe -PassThru
Start-Sleep -Seconds 8
$process.Refresh()
if ($process.HasExited) { throw "Packaged application exited during startup with code $($process.ExitCode)." }
Stop-Process -Id $process.Id -Force

$iscc = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6/ISCC.exe"
if (-not (Test-Path $iscc)) { throw "Install Inno Setup 6 before packaging." }
& $iscc "/DAppVersion=$Version" "packaging/BD-ALPR.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed with exit code $LASTEXITCODE" }

$installedWix = dotnet tool list --global | Select-String '^wix\s'
if ($installedWix) {
    dotnet tool update --global wix --version 5.0.2
} else {
    dotnet tool install --global wix --version 5.0.2
}
if ($LASTEXITCODE -ne 0) { throw "WiX Toolset v5 installation/update failed." }
$env:PATH += ";$env:USERPROFILE/.dotnet/tools"
wix build -arch x64 -d AppVersion=$Version -d PublishDir="$root/dist/app/BD-ALPR" -o "$root/dist/installer/BD-ALPR-$Version-x64.msi" packaging/Product.wxs
if ($LASTEXITCODE -ne 0) { throw "WiX MSI build failed with exit code $LASTEXITCODE" }

$setup = "$root/dist/installer/BD-ALPR-Setup-$Version.exe"
$msi = "$root/dist/installer/BD-ALPR-$Version-x64.msi"
foreach ($artifact in @($setup, $msi)) {
    if (-not (Test-Path $artifact)) { throw "Missing installer artifact: $artifact" }
    if ((Get-Item $artifact).Length -lt 100KB) { throw "Installer artifact is unexpectedly small: $artifact" }
}
Get-FileHash $setup,$msi -Algorithm SHA256 |
    ForEach-Object { "$($_.Hash)  $($_.Path | Split-Path -Leaf)" } |
    Set-Content "$root/dist/installer/SHA256SUMS.txt"
Write-Host "Windows x64 EXE and MSI artifacts were built from the same application payload and startup-smoke-tested."
