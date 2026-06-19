# Build the WINDOWS 7-compatible portable ("green") build of EZCAD Auto Layout.
#
# Why a separate build:
#   Python 3.9+ (incl. our normal 3.12 build) CANNOT run on Windows 7 -- they
#   depend on api-ms-win-core-path-l1-1-0.dll, an API set that only exists on
#   Windows 8 and later. On Win7 you get "缺 api-ms-win-core-path-l1-1-0.dll" /
#   "Failed to load python3xx.dll". Python 3.8 is the LAST Python that supports
#   Windows 7, so this build uses it (+ PyInstaller 5.13.2, a Win7-safe boot-
#   loader, and Pillow <11 which still ships 3.8 wheels).
#
# Output: release\EzcadAutoLayout-v0.1.0-win7.zip  (green/portable: unzip & run,
#   no install, no Python required). Bypasses the installer entirely.
#
# Requires Python 3.8 (64-bit) registered with the py launcher: `py -3.8`.
# (Install: python.org python-3.8.10-amd64.exe, /quiet Include_launcher=0.)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$ver = "0.1.0"

Write-Host "Checking Python 3.8 ..."
py -3.8 -c "import sys; sys.exit(0 if sys.version_info[:2]==(3,8) else 1)"
if ($LASTEXITCODE -ne 0) {
    throw "Python 3.8 not found via 'py -3.8'. Install Python 3.8 (64-bit) first."
}

Write-Host "Installing Win7 build deps into Python 3.8 (pinned for Win7) ..."
py -3.8 -m pip install --disable-pip-version-check --no-warn-script-location `
    "pillow<11" "pyinstaller==5.13.2"

Write-Host "Building with PyInstaller (one-folder, windowed, Python 3.8) ..."
py -3.8 -m PyInstaller `
    --noconfirm --clean --windowed `
    --name EzcadAutoLayout `
    --distpath dist\win7 `
    --workpath build\win7 `
    --specpath build\win7 `
    --hidden-import PIL.ImageTk `
    --exclude-module PIL.AvifImagePlugin `
    main.py

$exe = "dist\win7\EzcadAutoLayout\EzcadAutoLayout.exe"
if (-not (Test-Path $exe)) { throw "Build failed: $exe not found." }
Write-Host "Build done -> $exe"

# Portable "green" deliverable: zip the one-folder build.
New-Item -ItemType Directory -Force release | Out-Null
$zip = "release\EzcadAutoLayout-v$ver-win7.zip"
Compress-Archive -Path dist\win7\EzcadAutoLayout -DestinationPath $zip -Force
Write-Host "Win7 green zip -> $zip"
