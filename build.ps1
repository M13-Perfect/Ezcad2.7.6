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
py -3.12 -m pip install --disable-pip-version-check pillow pyinstaller

Write-Host "Building with PyInstaller (one-folder, windowed)..."
py -3.12 -m PyInstaller `
    --noconfirm --clean --windowed `
    --name EzcadAutoLayout `
    --hidden-import PIL.ImageTk `
    main.py

Write-Host ""
Write-Host "Build done -> dist\EzcadAutoLayout\EzcadAutoLayout.exe"
Write-Host "Zip the dist\EzcadAutoLayout folder and hand that to the customer."
