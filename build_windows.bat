@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

echo [1/4] Cleaning previous build artifacts...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist release rmdir /s /q release
mkdir release

echo [2/4] Running PyInstaller (onedir windowed build)...
python -m PyInstaller --noconfirm --clean ECG_Signal_Processing_Lab.spec
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    exit /b 1
)

echo [3/4] Copying quickstart and data attribution notice into distribution folder...
copy /y "docs\WINDOWS_QUICKSTART.txt" "dist\ECG_Signal_Processing_Lab\README_QUICKSTART.txt" >nul
copy /y "data\DATA_LICENSE_AND_ATTRIBUTION.md" "dist\ECG_Signal_Processing_Lab\DATA_LICENSE_AND_ATTRIBUTION.md" >nul

echo [4/4] Creating release archive EE301FZ_ECG_Windows_x64_v1.0.0.zip...
powershell -NoProfile -Command "Compress-Archive -Path 'dist\ECG_Signal_Processing_Lab' -DestinationPath 'release\EE301FZ_ECG_Windows_x64_v1.0.0.zip' -Force"
if errorlevel 1 (
    echo [ERROR] Compress-Archive failed.
    exit /b 1
)

powershell -NoProfile -Command "$item = Get-Item 'release\EE301FZ_ECG_Windows_x64_v1.0.0.zip'; $hash = (Get-FileHash $item.FullName -Algorithm SHA256).Hash; Write-Host ('Archive: ' + $item.FullName); Write-Host ('Size (bytes): ' + $item.Length); Write-Host ('Size (MB): ' + [math]::Round($item.Length / 1MB, 2)); Write-Host ('SHA-256: ' + $hash)"

echo Done.
endlocal
