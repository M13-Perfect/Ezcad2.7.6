# Build the portable ("green") Windows build of EZCAD Auto Layout.
#
# Output: dist\EzcadAutoLayout\  (a self-contained folder; the .exe is inside).
# Ship that folder zipped — the customer unzips and runs the .exe, no install,
# no Python required. Config (settings.json) is created next to the .exe on
# first save.
#
# Requires the standard Windows Python 3.12 (NOT msys2 python).

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host "Installing build dependencies into Python 3.12..."
py -3.12 -m pip install --disable-pip-version-check pillow pyinstaller customtkinter

Write-Host "Building with PyInstaller (one-folder, windowed)..."
py -3.12 -m PyInstaller `
    --noconfirm --clean --windowed `
    --name EzcadAutoLayout `
    --collect-all customtkinter `
    --hidden-import PIL.ImageTk `
    --exclude-module PIL.AvifImagePlugin `
    main.py

Write-Host "Build done -> dist\EzcadAutoLayout\EzcadAutoLayout.exe"

# Portable "green" deliverable: zip the one-folder build.
New-Item -ItemType Directory -Force release | Out-Null
Compress-Archive -Path dist\EzcadAutoLayout -DestinationPath release\EzcadAutoLayout-v0.1.0.zip -Force
Write-Host "Green zip -> release\EzcadAutoLayout-v0.1.0.zip"

# Installer (double-click install + uninstall) if Inno Setup is available.
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if ($iscc) {
    Write-Host "Compiling installer with Inno Setup..."
    & $iscc installer.iss | Out-Null
    Write-Host "Installer -> release\EzcadAutoLayout-Setup-v0.1.0.exe"
} else {
    Write-Host "Inno Setup (iscc) not found; skipping installer."
    Write-Host "Install it user-level with: scoop bucket add extras; scoop install inno-setup"
}
