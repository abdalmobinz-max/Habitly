$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$PythonExe = Join-Path $PSScriptRoot ".build-venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

Write-Host "1/4 Verifying Habitly Pro icon (assets\habitly.ico)..." -ForegroundColor Cyan
if (-not (Test-Path "assets\habitly.ico")) {
    & $PythonExe "scripts\generate_icon.py"
    if ($LASTEXITCODE -ne 0) { throw "Icon generation failed." }
}

Write-Host "2/4 Compiling pure native PySide6 executable with PyInstaller..." -ForegroundColor Cyan
& $PythonExe -m PyInstaller --noconfirm --clean "HabitlyPro.spec"
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

$BuiltExe = Join-Path $PSScriptRoot "dist\Habitly-Pro-v1.1.0.exe"
if (-not (Test-Path $BuiltExe)) {
    throw "Build failed: dist\Habitly-Pro-v1.1.0.exe not found."
}

$ReleaseDir = Join-Path $PSScriptRoot "releases\v1.1.0"
New-Item -ItemType Directory -Path $ReleaseDir -Force | Out-Null

Write-Host "3/4 Compiling Windows Installer releases\v1.1.0\Habitly-Pro-v1.1.0-Setup.exe..." -ForegroundColor Cyan
$IsccCandidates = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
)
$Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    throw "Inno Setup 6 (ISCC.exe) not found."
}
& $Iscc "installer\HabitlyPro.iss"
if ($LASTEXITCODE -ne 0) {
    throw "ISCC failed with exit code $LASTEXITCODE"
}

Write-Host "4/4 Cleaning temporary build\ and dist\ directories..." -ForegroundColor Cyan
if (Test-Path (Join-Path $PSScriptRoot "build")) { Remove-Item (Join-Path $PSScriptRoot "build") -Recurse -Force }
if (Test-Path (Join-Path $PSScriptRoot "dist")) { Remove-Item (Join-Path $PSScriptRoot "dist") -Recurse -Force }

Get-ChildItem $ReleaseDir | Select-Object Name, LastWriteTime, @{Name="SizeMB";Expression={[math]::Round($_.Length / 1MB, 2)}}
